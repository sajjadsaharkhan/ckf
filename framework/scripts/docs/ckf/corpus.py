"""The corpus: bundle discovery plus every cross-document index.

A :class:`Corpus` is built once per run and shared by all rules, so that
uniqueness checks, relationship resolution, orphan detection, and category
medians never re-walk the tree.
"""

from __future__ import annotations

import fnmatch
import os
import statistics
from collections import defaultdict
from typing import Dict, Iterable, List, Optional, Set

from .document import Document, read_document
from .profile import Profile

DEFAULT_IGNORE_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".idea", ".vs"}


class Corpus:
    def __init__(self, profile: Profile, documents: List[Document]):
        self.profile = profile
        self.documents = documents

        self.by_path: Dict[str, Document] = {doc.rel_path: doc for doc in documents}
        self.by_concept: Dict[str, Document] = {doc.concept_id: doc for doc in documents}

        self.by_id: Dict[str, List[Document]] = defaultdict(list)
        self.by_type: Dict[str, List[Document]] = defaultdict(list)
        for doc in documents:
            if doc.id:
                self.by_id[doc.id].append(doc)
            if doc.type:
                self.by_type[doc.type].append(doc)

        self._category_medians: Dict[str, Optional[float]] = {}
        self._inbound: Optional[Dict[str, Set[str]]] = None
        self._outbound: Optional[Dict[str, Set[str]]] = None

    # -- selection ---------------------------------------------------------

    @property
    def concepts(self) -> List[Document]:
        """Every non-reserved document, i.e. everything that carries a ``type``."""
        return [doc for doc in self.documents if not doc.is_reserved]

    @property
    def authored(self) -> List[Document]:
        """Concepts a person or an agent wrote, excluding derived artefacts."""
        return [doc for doc in self.concepts if not doc.is_generated]

    def authored_of_type(self, type_name: str) -> List[Document]:
        return [doc for doc in self.by_type.get(type_name, []) if not doc.is_generated]

    def of_type(self, type_name: str) -> List[Document]:
        return list(self.by_type.get(type_name, []))

    def active_of_type(self, type_name: str) -> List[Document]:
        return [doc for doc in self.by_type.get(type_name, []) if doc.status == "active"]

    def siblings(self, doc: Document) -> List[Document]:
        return [
            other
            for other in self.concepts
            if other.rel_path != doc.rel_path and other.type == doc.type
        ]

    # -- resolution --------------------------------------------------------

    def resolve(self, reference: str) -> Optional[Document]:
        """Resolve a typed-relationship target given as an id or a bundle path."""
        if not reference:
            return None
        token = str(reference).strip()

        matches = self.by_id.get(token)
        if matches:
            return matches[0]

        candidate = token.lstrip("/")
        if candidate.endswith(".md"):
            candidate = candidate[:-3]
        if candidate in self.by_concept:
            return self.by_concept[candidate]

        bundle_prefix = self.profile.bundle_dir + "/"
        if candidate.startswith(bundle_prefix):
            trimmed = candidate[len(bundle_prefix):]
            if trimmed in self.by_concept:
                return self.by_concept[trimmed]
        return None

    def resolve_link(self, doc: Document, target: str) -> Optional[str]:
        """Resolve a prose link to a bundle-relative path, or ``None`` if external."""
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            return None
        path = target.split("#", 1)[0].split("?", 1)[0]
        if not path:
            return None
        if path.startswith("/"):
            return path.lstrip("/")
        base = os.path.dirname(doc.rel_path)
        return os.path.normpath(os.path.join(base, path)).replace(os.sep, "/")

    def path_exists_in_bundle(self, rel_path: str) -> bool:
        if rel_path in self.by_path:
            return True
        return os.path.exists(os.path.join(self.profile.bundle_root, rel_path))

    # -- graph -------------------------------------------------------------

    def _build_graph(self) -> None:
        inbound: Dict[str, Set[str]] = defaultdict(set)
        outbound: Dict[str, Set[str]] = defaultdict(set)
        doc_fields = [
            name
            for name, config in self.profile.relationships.items()
            if config.get("targets", "document") == "document"
        ]
        for doc in self.concepts:
            # A generated artefact links to everything it indexes. Counting
            # those as inbound edges would mean nothing is ever an orphan.
            if doc.is_generated:
                continue
            for field in doc_fields:
                for reference in doc.list_field(field):
                    target = self.resolve(reference)
                    if target is not None:
                        outbound[doc.rel_path].add(target.rel_path)
                        inbound[target.rel_path].add(doc.rel_path)
            for link in doc.links:
                resolved = self.resolve_link(doc, link.target)
                if resolved and resolved in self.by_path:
                    outbound[doc.rel_path].add(resolved)
                    inbound[resolved].add(doc.rel_path)
        self._inbound = inbound
        self._outbound = outbound

    def inbound(self, doc: Document) -> Set[str]:
        if self._inbound is None:
            self._build_graph()
        assert self._inbound is not None
        return self._inbound.get(doc.rel_path, set())

    def outbound(self, doc: Document) -> Set[str]:
        if self._outbound is None:
            self._build_graph()
        assert self._outbound is not None
        return self._outbound.get(doc.rel_path, set())

    def degree(self, doc: Document) -> int:
        return len(self.inbound(doc)) + len(self.outbound(doc))

    def typed_inbound(self, doc: Document, field: str) -> List[Document]:
        out: List[Document] = []
        for other in self.concepts:
            for reference in other.list_field(field):
                if self.resolve(reference) is doc:
                    out.append(other)
                    break
        return out

    # -- statistics --------------------------------------------------------

    def category_median_length(self, type_name: str) -> Optional[float]:
        if type_name in self._category_medians:
            return self._category_medians[type_name]
        config = self.profile.type_config(type_name)
        mode = config.length_counts if config else "body"
        lengths = [doc.length(mode) for doc in self.by_type.get(type_name, [])]
        minimum = int(self.profile.threshold("median_min_documents", 5))
        result = statistics.median(lengths) if len(lengths) >= minimum else None
        self._category_medians[type_name] = result
        return result


# --------------------------------------------------------------------------
# discovery
# --------------------------------------------------------------------------

def discover(profile: Profile, paths: Optional[Iterable[str]] = None) -> Corpus:
    """Build a corpus from the whole bundle, or from an explicit file list.

    An explicit list still loads the whole bundle for cross-document
    context; the caller decides which documents to *report* on.
    """
    documents = _load_bundle(profile)
    corpus = Corpus(profile, documents)
    if paths:
        corpus.selected = _select(corpus, profile, paths)  # type: ignore[attr-defined]
    else:
        corpus.selected = [doc for doc in documents]  # type: ignore[attr-defined]
    return corpus


def _load_bundle(profile: Profile) -> List[Document]:
    root = profile.bundle_root
    documents: List[Document] = []
    if not os.path.isdir(root):
        return documents

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name for name in dirnames if name not in DEFAULT_IGNORE_DIRS and not name.startswith(".")
        )
        for filename in sorted(filenames):
            if not filename.endswith(".md"):
                continue
            full = os.path.join(dirpath, filename)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if _ignored(rel, profile.ignore_globs):
                continue
            documents.append(read_document(full, root))
    return documents


def _select(corpus: Corpus, profile: Profile, paths: Iterable[str]) -> List[Document]:
    selected: List[Document] = []
    seen: Set[str] = set()
    for entry in paths:
        absolute = os.path.abspath(entry)
        rel = os.path.relpath(absolute, profile.bundle_root).replace(os.sep, "/")
        doc = corpus.by_path.get(rel)
        if doc is None and os.path.isfile(absolute) and absolute.endswith(".md"):
            doc = read_document(absolute, profile.bundle_root)
        if doc is not None and doc.rel_path not in seen:
            seen.add(doc.rel_path)
            selected.append(doc)
    return selected


def _ignored(rel_path: str, patterns: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(rel_path, pattern) for pattern in patterns)


def list_bundle_files(profile: Profile) -> List[str]:
    """Every file in the bundle, bundle-relative, including non-markdown."""
    root = profile.bundle_root
    out: List[str] = []
    if not os.path.isdir(root):
        return out
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name for name in dirnames if name not in DEFAULT_IGNORE_DIRS and not name.startswith(".")
        )
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            full = os.path.join(dirpath, filename)
            out.append(os.path.relpath(full, root).replace(os.sep, "/"))
    return out
