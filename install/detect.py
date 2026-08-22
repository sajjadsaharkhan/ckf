"""Detect what kind of project we are installing into.

The point of detection is not cleverness — it is that gate V4 ("could an
analyzer enforce this?") is useless in the abstract. It has to name a
mechanism that exists in *this* repository. So the installer works out the
language, where code and tests live, and which enforcement tools are already
present, and writes those into the profile's ``project:`` block.

Everything detected is a default the human can override, and every value is
reported before anything is written.
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List, Optional, Tuple

SKIP_DIRS = {
    ".git", ".github", ".gitlab", "node_modules", "__pycache__", ".venv", "venv",
    "dist", "build", "bin", "obj", "target", ".idea", ".vs", ".vscode", "vendor",
    ".docmeta", ".claude", ".next", ".nuxt", "coverage", ".pytest_cache", ".mypy_cache",
}

#: marker file -> (language, [enforcement mechanisms available once present])
LANGUAGE_MARKERS: List[Tuple[str, str, List[str]]] = [
    ("*.sln",              "csharp",     ["Roslyn analyzer", "EditorConfig severity rule",
                                          "NetArchTest architecture test", "EF Core convention"]),
    ("*.slnx",             "csharp",     ["Roslyn analyzer", "EditorConfig severity rule",
                                          "NetArchTest architecture test", "EF Core convention"]),
    ("*.csproj",           "csharp",     ["Roslyn analyzer", "EditorConfig severity rule",
                                          "NetArchTest architecture test", "EF Core convention"]),
    ("pom.xml",            "java",       ["ArchUnit test", "Checkstyle rule", "SpotBugs detector",
                                          "Error Prone check"]),
    ("build.gradle",       "java",       ["ArchUnit test", "Detekt rule", "Checkstyle rule"]),
    ("build.gradle.kts",   "kotlin",     ["ArchUnit test", "Detekt rule", "Konsist test"]),
    ("go.mod",             "go",         ["go vet check", "golangci-lint rule",
                                          "custom analysis pass", "depguard rule"]),
    ("Cargo.toml",         "rust",       ["clippy lint", "a compile-time type constraint",
                                          "cargo-deny rule"]),
    ("pyproject.toml",     "python",     ["ruff rule", "mypy strictness setting",
                                          "import-linter contract", "a pytest architecture test"]),
    ("setup.py",           "python",     ["ruff rule", "mypy strictness setting",
                                          "import-linter contract"]),
    ("requirements.txt",   "python",     ["ruff rule", "flake8 plugin", "import-linter contract"]),
    ("composer.json",      "php",        ["PHPStan rule", "Psalm plugin", "Deptrac layer rule",
                                          "PHP_CodeSniffer sniff"]),
    ("Gemfile",            "ruby",       ["RuboCop cop", "Packwerk boundary", "a sorbet signature"]),
    ("tsconfig.json",      "typescript", ["ESLint rule", "a TypeScript type constraint",
                                          "dependency-cruiser rule"]),
    ("package.json",       "javascript", ["ESLint rule", "dependency-cruiser rule"]),
]

SOURCE_CANDIDATES = ["src", "lib", "app", "internal", "cmd", "pkg", "source", "packages"]
TEST_CANDIDATES = ["tests", "test", "spec", "specs", "__tests__", "src/test"]


class Detection:
    def __init__(self, root: str):
        self.root = root
        self.language: str = "unknown"
        self.languages: List[str] = []
        self.source_dirs: List[str] = []
        self.test_dirs: List[str] = []
        self.enforcement: List[str] = []
        self.ci: Optional[str] = None
        self.is_git = os.path.isdir(os.path.join(root, ".git"))
        self.existing_docs_dir: Optional[str] = None
        self.existing_docs: List[str] = []
        self.has_claude_dir = os.path.isdir(os.path.join(root, ".claude"))
        self.has_claude_md = os.path.isfile(os.path.join(root, "CLAUDE.md"))
        self.contexts: List[str] = []

    def to_dict(self) -> Dict:
        return {
            "language": self.language,
            "languages": self.languages,
            "source_dirs": self.source_dirs,
            "test_dirs": self.test_dirs,
            "enforcement": self.enforcement,
            "ci": self.ci,
            "is_git": self.is_git,
            "existing_docs_dir": self.existing_docs_dir,
            "existing_docs": self.existing_docs,
            "contexts": self.contexts,
        }


def detect(root: str) -> Detection:
    result = Detection(os.path.abspath(root))
    _detect_language(result)
    _detect_layout(result)
    _detect_ci(result)
    _detect_existing_docs(result)
    _detect_contexts(result)
    return result


# --------------------------------------------------------------------------

def _detect_language(result: Detection) -> None:
    import fnmatch

    top = _listdir(result.root)
    found: List[Tuple[str, List[str]]] = []
    for pattern, language, mechanisms in LANGUAGE_MARKERS:
        if any(fnmatch.fnmatch(name, pattern) for name in top):
            found.append((language, mechanisms))
            continue
        # A solution or manifest one level down is common.
        for entry in top:
            sub = os.path.join(result.root, entry)
            if not os.path.isdir(sub) or entry in SKIP_DIRS:
                continue
            if any(fnmatch.fnmatch(name, pattern) for name in _listdir(sub)):
                found.append((language, mechanisms))
                break

    seen: List[str] = []
    mechanisms: List[str] = []
    for language, mech in found:
        if language not in seen:
            seen.append(language)
            mechanisms.extend(mech)

    # TypeScript implies JavaScript tooling; keep the more specific one.
    if "typescript" in seen and "javascript" in seen:
        seen.remove("javascript")

    result.languages = seen
    result.language = seen[0] if seen else "unknown"
    result.enforcement = list(dict.fromkeys(mechanisms)) or [
        "a linter rule", "an architecture test", "a schema constraint", "a type constraint"
    ]


def _detect_layout(result: Detection) -> None:
    for name in SOURCE_CANDIDATES:
        path = os.path.join(result.root, name)
        if os.path.isdir(path) and _has_source_files(path):
            result.source_dirs.append(name)
    if not result.source_dirs:
        # Flat layout: treat the repository root's code directories as source.
        for entry in sorted(_listdir(result.root)):
            path = os.path.join(result.root, entry)
            if entry in SKIP_DIRS or not os.path.isdir(path):
                continue
            if _has_source_files(path):
                result.source_dirs.append(entry)
        result.source_dirs = result.source_dirs[:4]

    for name in TEST_CANDIDATES:
        path = os.path.join(result.root, name)
        if os.path.isdir(path):
            result.test_dirs.append(name)
    if not result.test_dirs:
        for source in result.source_dirs:
            candidate = os.path.join(result.root, source, "test")
            if os.path.isdir(candidate):
                result.test_dirs.append(f"{source}/test")


_SOURCE_EXT = {
    ".py", ".cs", ".java", ".kt", ".go", ".rs", ".ts", ".tsx", ".js", ".jsx",
    ".php", ".rb", ".scala", ".swift", ".c", ".cc", ".cpp", ".h", ".hpp", ".m",
}


def _has_source_files(path: str, depth: int = 3) -> bool:
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        if dirpath[len(path):].count(os.sep) >= depth:
            dirnames[:] = []
        for filename in filenames:
            if os.path.splitext(filename)[1] in _SOURCE_EXT:
                return True
    return False


def _detect_ci(result: Detection) -> None:
    if os.path.isdir(os.path.join(result.root, ".github", "workflows")):
        result.ci = "github"
    elif os.path.isfile(os.path.join(result.root, ".gitlab-ci.yml")) or os.path.isdir(
        os.path.join(result.root, ".gitlab")
    ):
        result.ci = "gitlab"
    elif os.path.isdir(os.path.join(result.root, ".github")):
        result.ci = "github"


_DOC_DIR_CANDIDATES = ["docs", "doc", "documentation"]


def _detect_existing_docs(result: Detection) -> None:
    for name in _DOC_DIR_CANDIDATES:
        path = os.path.join(result.root, name)
        if not os.path.isdir(path):
            continue
        found: List[str] = []
        for dirpath, dirnames, filenames in os.walk(path):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
            for filename in sorted(filenames):
                if filename.endswith(".md"):
                    full = os.path.join(dirpath, filename)
                    found.append(os.path.relpath(full, result.root).replace(os.sep, "/"))
        if found:
            result.existing_docs_dir = name
            result.existing_docs = found
            return
        if result.existing_docs_dir is None:
            result.existing_docs_dir = name


def _detect_contexts(result: Detection) -> None:
    """Guess bounded-context names from the source layout.

    Only a starting point. The context vocabulary is closed and the human owns
    it; guessing wrong here is cheap because the installer shows the list.
    """
    candidates: List[str] = []
    markers = ("domain", "modules", "contexts", "features", "services", "apps", "packages")

    for source in result.source_dirs:
        base = os.path.join(result.root, source)
        for marker in markers:
            path = os.path.join(base, marker)
            if os.path.isdir(path):
                candidates.extend(
                    _slug(name) for name in sorted(_listdir(path))
                    if os.path.isdir(os.path.join(path, name)) and name not in SKIP_DIRS
                )
        if not candidates:
            for name in sorted(_listdir(base)):
                path = os.path.join(base, name)
                if os.path.isdir(path) and name not in SKIP_DIRS and not name.startswith("."):
                    candidates.append(_slug(name))

    seen: List[str] = []
    for candidate in candidates:
        if candidate and candidate not in seen and len(candidate) > 1:
            seen.append(candidate)
    result.contexts = seen[:8]


def _slug(name: str) -> str:
    name = re.sub(r"\.(?:[A-Za-z]+)$", "", name)
    name = re.sub(r"(?<!^)(?=[A-Z])", "-", name)
    name = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").lower()
    return name


def _listdir(path: str) -> List[str]:
    try:
        return os.listdir(path)
    except OSError:
        return []


def guess_project_name(root: str) -> str:
    """Prefer a declared package name over the directory name."""
    package = os.path.join(root, "package.json")
    if os.path.isfile(package):
        try:
            with open(package, "r", encoding="utf-8") as handle:
                name = json.load(handle).get("name")
            if name:
                return str(name).split("/")[-1]
        except (OSError, ValueError):
            pass
    return os.path.basename(os.path.abspath(root)) or "project"
