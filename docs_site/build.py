#!/usr/bin/env python3
"""Static site generator for the CKF docs site.

Replaces MkDocs. Reads docs/**/*.md (the source of truth, untouched), renders
it through the visual design ported from ckf-document/CKF Docs Site.dc.html,
and writes a static site with the same use_directory_urls layout MkDocs used
(docs/guide/install.md -> site/guide/install/index.html), so existing external
links keep working.

Usage:
    python3 docs_site/build.py [--site-dir site] [--strict]

--strict fails the build (nonzero exit, full list printed) if any internal
markdown link or #anchor fails to resolve. This replaces mkdocs's
validation.links.not_found/anchors, which `mkdocs build --strict` used to
enforce.
"""
from __future__ import annotations

import argparse
import html as _html
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

import markdown
from pymdownx.slugs import slugify
from pymdownx.superfences import fence_code_format

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
THEME_DIR = Path(__file__).resolve().parent / "theme"
REPO_EDIT_BASE = "https://github.com/sajjadsaharkhan/ckf/edit/main/docs/"

# --------------------------------------------------------------------------
# Nav data — single source of truth for the sidebar AND the full page list.
# Mirrors the old mkdocs.yml `nav:` tree 1:1 (same titles, same order).
# --------------------------------------------------------------------------

GUIDE = [
    ("Installation", "guide/install.md"),
    ("Adopting CKF", "guide/adopting.md"),
]

REFERENCE = [
    ("The profile", "reference/profile.md"),
    ("Validator rules", "reference/validator-rules.md"),
    ("CLAUDE.md example", "reference/claude-md.md"),
    ("Architecture", "reference/architecture.md"),
]

# (number, title, filename-stem)
CHAPTERS = [
    ("01", "Principles", "01-principles"),
    ("02", "Knowledge admission", "02-knowledge-admission"),
    ("03", "Routing", "03-routing"),
    ("04", "Document taxonomy", "04-document-taxonomy"),
    ("05", "Repository structure", "05-repository-structure"),
    ("06", "OKF profile", "06-okf-profile"),
    ("07", "Document templates", "07-document-templates"),
    ("08", "Relationships", "08-relationships"),
    ("09", "Granularity", "09-granularity"),
    ("10", "Homogeneity", "10-homogeneity"),
    ("11", "Document lifecycle", "11-document-lifecycle"),
    ("12", "Commands", "12-commands"),
    ("13", "Hooks and agents", "13-hooks-and-agents"),
    ("14", "Validation", "14-validation"),
    ("15", "Drift detection", "15-drift-detection"),
    ("16", "Generated documentation", "16-generated-documentation"),
    ("17", "Quality governance", "17-quality-governance"),
    ("18", "Evolution and migration", "18-evolution-and-migration"),
    ("19", "Implementation plan", "19-implementation-plan"),
    ("20", "Design review", "20-design-review"),
]

# (title, filename, exemplar-type-or-None)
EXEMPLARS = [
    ("Overview", "index.md", None),
    ("Charter", "charter.md", "Charter"),
    ("Decision", "decision-0007-lazy-expiry.md", "Decision"),
    ("Domain", "domain-org-credit-account.md", "Domain"),
    ("Flow", "flow-authorize-spend.md", "Flow"),
    ("Interface", "interface-paypal.md", "Interface"),
    ("Rule", "rule-persistence.md", "Rule"),
    ("Runbook", "runbook-cycle-close-stuck.md", "Runbook"),
    ("Term", "term-allocation.md", "Term"),
]

# Home page content — ported directly from the pipelineStages/FEATURES/TYPES
# data in ckf-document/CKF Docs Site.dc.html (the Claude Design canvas this
# site's look comes from), not derived from docs/index.md's markdown. Same
# underlying facts, the design's own presentation of them.
PIPELINE_STAGES = [
    ("01", "Admission", "Five mandatory value gates. About 70% of candidates are rejected, each with a named destination.", "Charter"),
    ("02", "Routing", "A deterministic table sorts survivors into one of eight document types.", "Rule"),
    ("03", "Granularity", "Create, merge, or split — governed by falsifiable claims, never by length.", "Domain"),
    ("04", "Draft → Validator", "Checked against a real exemplar, then against 67 data-driven rules.", "Flow"),
    ("05", "Fresh-context review", "A subagent that never saw the drafting session judges whether it should exist.", "Interface"),
    ("06", "Approval → CI gate", "Only a human admits a document. Only the CI gate is unconditional.", "Runbook"),
]

FEATURES = [
    ("Admission gates", "Five conjunctive tests run before any question of document type. Rejections name a destination, and every outcome is logged.", "Charter"),
    ("Eight document types", "Each with a distinct mutability, audience, and natural update trigger. Disable any your project does not need.", "Rule"),
    ("A data-driven profile", "Every rule, band, field, and threshold lives in one profile.yaml. Migration becomes a computation rather than an audit.", "Domain"),
    ("67 validator rules", "Every violation carries a stated fix — safe for an agent to act on, safe to block a commit with.", "Flow"),
    ("Deterministic blocking only", "A hook blocks solely when the condition is deterministic and mechanically fixable. Judgment warns and proposes; it never gates.", "Interface"),
    ("A typed knowledge graph", "Five authored relationships; every inverse is generated. The graph never contains a half-updated lie.", "Runbook"),
    ("Ten drift classes", "Validation asks whether a document is well-formed. Drift asks whether it is still true. Drift never blocks a commit.", "Decision"),
    ("Seven health metrics", "Rejection rate, fragmentation, staleness, enforcement debt, and more. Every audit ends in exactly one recommended action.", "Term"),
    ("One-command install", "Detects language, layout, CI, and enforcement tools; grandfathers an existing corpus so the gate can go on immediately.", "Charter"),
]

# name -> (immutable, autoloaded)
TYPE_FLAGS = {
    "Charter": (False, True),
    "Decision": (True, False),
    "Rule": (False, True),
    "Domain": (False, False),
    "Flow": (False, False),
    "Term": (False, False),
    "Interface": (False, False),
    "Runbook": (False, False),
}

HOME_STARVATION_TEXT = "Nobody writes anything down. Every decision is re-derived, every invariant rediscovered by breaking it."
HOME_FLOODING_TEXT = "An agent writes a plausible document in nine seconds. Given any capture mechanism at all, it produces hundreds — and then retrieves its own low-value output as authoritative context."

HOME_SRC = "index.md"
RATIONALE_OVERVIEW_SRC = "proposal/index.md"
TOTAL_RATIONALE_SECTIONS = len(CHAPTERS) + 1  # 20 chapters + the overview


def make_pages() -> list[dict]:
    pages = [{"src": HOME_SRC, "title": "Home", "kind": "home"}]
    for title, src in GUIDE:
        pages.append({"src": src, "title": title, "kind": "guide"})
    for title, src in REFERENCE:
        pages.append({"src": src, "title": title, "kind": "reference"})
    pages.append({"src": RATIONALE_OVERVIEW_SRC, "title": "Overview", "kind": "rationale-overview"})
    for i, (num, title, stem) in enumerate(CHAPTERS):
        pages.append({
            "src": f"proposal/{stem}.md", "title": title, "kind": "chapter",
            "chapter_num": num, "chapter_index": i,
        })
    for title, fname, etype in EXEMPLARS:
        kind = "exemplar-overview" if etype is None else "exemplar"
        pages.append({
            "src": f"proposal/exemplars/{fname}", "title": title, "kind": kind,
            "exemplar_type": etype,
        })
    return pages


TEMPLATE_FOR_KIND = {
    "home": "sans", "guide": "sans", "reference": "sans",
    "rationale-overview": "reading", "chapter": "reading",
    "exemplar-overview": "reading", "exemplar": "reading",
}

EYEBROW_FOR_KIND = {
    "guide": "GUIDE", "reference": "REFERENCE",
    "rationale-overview": "DESIGN RATIONALE",
    "exemplar-overview": "EXEMPLARS", "exemplar": "EXEMPLARS",
}


# --------------------------------------------------------------------------
# Markdown conversion
# --------------------------------------------------------------------------

def make_markdown() -> markdown.Markdown:
    return markdown.Markdown(
        extensions=[
            "toc", "tables", "admonition", "def_list", "attr_list", "md_in_html",
            "pymdownx.details", "pymdownx.highlight", "pymdownx.inlinehilite",
            "pymdownx.keys", "pymdownx.superfences",
        ],
        extension_configs={
            "toc": {
                "slugify": slugify(case="lower"),
                "permalink": True,
                "permalink_title": "Link to this section",
                "toc_depth": 3,
            },
            "pymdownx.highlight": {
                "anchor_linenums": True,
                "line_spans": "__span",
                "pygments_lang_class": True,
            },
            "pymdownx.superfences": {
                "custom_fences": [
                    {"name": "mermaid", "class": "mermaid", "format": fence_code_format},
                ]
            },
        },
    )


# Bare `markdown` boolean attribute (as MkDocs-Material docs recommend, e.g.
# `<div class="grid cards" markdown>`) needs an explicit value for
# Python-Markdown's md_in_html extension to recognize it.
_BARE_MARKDOWN_ATTR_RE = re.compile(r"(<\w+[^>]*?)\smarkdown(\s*>)")


def _normalize_bare_markdown_attr(text: str) -> str:
    return _BARE_MARKDOWN_ATTR_RE.sub(r'\1 markdown="1"\2', text)


def convert_page(src: str):
    text = (DOCS_DIR / src).read_text(encoding="utf-8")
    text = _normalize_bare_markdown_attr(text)
    md = make_markdown()
    body = md.convert(text)
    ids = set()
    mini = []

    def walk(tokens):
        for t in tokens:
            ids.add(t["id"])
            if t["level"] in (2, 3):
                mini.append((t["level"], t["id"], t["name"]))
            walk(t.get("children") or [])

    walk(md.toc_tokens)
    return body, ids, mini


# --------------------------------------------------------------------------
# Output path / relative-link helpers
# --------------------------------------------------------------------------

def out_dir_for(src: str) -> str:
    """Directory (posix, no leading/trailing slash, '' for root) a source
    markdown path renders into, mirroring use_directory_urls: true."""
    if src == "index.md":
        return ""
    d = posixpath.dirname(src)
    stem = posixpath.basename(src)[: -len(".md")]
    if stem == "index":
        return d
    return f"{d}/{stem}" if d else stem


def out_file_for(src: str) -> str:
    d = out_dir_for(src)
    return f"{d}/index.html" if d else "index.html"


def rel_href(from_dir: str, to_dir: str, fragment: str | None = None) -> str:
    if from_dir == to_dir:
        rel = "."
    elif from_dir == "":
        rel = to_dir
    else:
        rel = posixpath.relpath(to_dir if to_dir else ".", from_dir)
    href = "./" if rel == "." else rel + "/"
    if fragment:
        href += "#" + fragment
    return href


# --------------------------------------------------------------------------
# Link rewriting + validation
# --------------------------------------------------------------------------

HREF_RE = re.compile(r'href="([^"]+)"')
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "//")


def rewrite_links(body_html: str, current_src: str, current_out_dir: str,
                   known_srcs: set[str], broken: list[tuple[str, str]]) -> str:
    current_dir = posixpath.dirname(current_src)

    def repl(m: re.Match) -> str:
        v = m.group(1)
        if v.startswith(EXTERNAL_PREFIXES) or v.startswith("#"):
            return m.group(0)
        path_part, _, frag = v.partition("#")
        if not path_part:
            return m.group(0)
        joined = posixpath.normpath(posixpath.join(current_dir, path_part)) if current_dir else posixpath.normpath(path_part)
        if joined not in known_srcs:
            broken.append((current_src, v))
            return m.group(0)
        target_out_dir = out_dir_for(joined)
        href = rel_href(current_out_dir, target_out_dir, frag or None)
        return f'href="{href}"'

    return HREF_RE.sub(repl, body_html)


def validate_anchors(pages: list[dict], page_ids: dict[str, set[str]],
                      broken: list[tuple[str, str]]) -> None:
    """Second pass: for every href that pointed at a known page WITH a
    fragment, confirm that fragment is a real heading id on the target page.
    (Cross-file existence was already checked during rewrite_links; this
    checks the fragment half, which needs every page's id set to be known
    already — hence a second pass over the raw source text.)"""
    known_srcs = {p["src"] for p in pages}
    for p in pages:
        src = p["src"]
        current_dir = posixpath.dirname(src)
        text = (DOCS_DIR / src).read_text(encoding="utf-8")
        for m in re.finditer(r'\]\(([^)\s]+)(?:\s+"[^"]*")?\)', text):
            v = m.group(1)
            if v.startswith(EXTERNAL_PREFIXES):
                continue
            if v.startswith("#"):
                if v[1:] not in page_ids.get(src, set()):
                    broken.append((src, v))
                continue
            path_part, _, frag = v.partition("#")
            if not path_part:
                continue
            joined = posixpath.normpath(posixpath.join(current_dir, path_part)) if current_dir else posixpath.normpath(path_part)
            if joined not in known_srcs:
                continue  # already reported by rewrite_links
            if frag and frag not in page_ids.get(joined, set()):
                broken.append((src, v))


# --------------------------------------------------------------------------
# HTML assembly
# --------------------------------------------------------------------------

LOGO_SVG = """<svg width="26" height="26" viewBox="0 0 40 40" fill="none">
<line x1="11" y1="6" x2="11" y2="34" stroke="var(--ink)" stroke-width="2.5" stroke-linecap="round"/>
<line x1="29" y1="6" x2="29" y2="34" stroke="var(--ink)" stroke-width="2.5" stroke-linecap="round"/>
<line x1="11" y1="20" x2="16.5" y2="20" stroke="var(--ink)" stroke-width="2.5" stroke-linecap="round"/>
<line x1="23.5" y1="20" x2="29" y2="20" stroke="var(--ink)" stroke-width="2.5" stroke-linecap="round"/>
<circle cx="20" cy="20" r="3.4" fill="var(--accent)"/>
</svg>"""

# Icons — same inline SVGs (24x24 viewBox, stroke-width 1.8, currentColor)
# used in ckf-document/CKF Docs Site.dc.html, ported verbatim. ICON_EXEMPLARS
# is new: the design's Next-grid had a "Knowledge graph" slot there instead,
# which this site drops (no real graph data source) in favor of Exemplars.
ICON_STARVATION = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">'
                    '<rect x="4" y="3" width="16" height="18" rx="1.5"/>'
                    '<line x1="8" y1="9" x2="16" y2="9" stroke-dasharray="1.5 2.5"/>'
                    '<line x1="8" y1="13" x2="16" y2="13" stroke-dasharray="1.5 2.5"/>'
                    '<line x1="8" y1="17" x2="12" y2="17" stroke-dasharray="1.5 2.5"/></svg>')
ICON_FLOODING = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">'
                  '<path d="M3 8h18M3 12.5h18M3 17h18" stroke-linecap="round"/></svg>')
ICON_INSTALL = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">'
                '<path d="M12 3v13M12 16l-5-5M12 16l5-5" stroke-linecap="round" stroke-linejoin="round"/>'
                '<path d="M4 19h16" stroke-linecap="round"/></svg>')
ICON_REFERENCE = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">'
                   '<rect x="4" y="3" width="16" height="18" rx="1.5"/>'
                   '<line x1="8" y1="8" x2="16" y2="8"/><line x1="8" y1="12" x2="16" y2="12"/>'
                   '<line x1="8" y1="16" x2="12" y2="16"/></svg>')
ICON_RATIONALE = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">'
                   '<path d="M5 4h9l5 5v11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z"/>'
                   '<line x1="8" y1="10" x2="15" y2="10"/><line x1="8" y1="14" x2="15" y2="14"/></svg>')
ICON_EXEMPLARS = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">'
                   '<path d="M12 3l9 5-9 5-9-5 9-5z" stroke-linejoin="round"/>'
                   '<path d="M3 13l9 5 9-5" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def render_sidebar(pages_by_src: dict[str, dict], current_src: str, current_out_dir: str, assets_rel: str) -> str:
    def link(src: str, title_html: str, extra_class: str = "") -> str:
        target_dir = out_dir_for(src)
        href = rel_href(current_out_dir, target_dir)
        active = " active" if src == current_src else ""
        return f'<a class="nav-link{extra_class}{active}" href="{href}">{title_html}</a>'

    guide_html = "".join(link(src, title) for title, src in GUIDE)
    reference_html = "".join(link(src, title) for title, src in REFERENCE)

    overview_html = link(RATIONALE_OVERVIEW_SRC, "Overview")
    chapters_html = "".join(
        link(f"proposal/{stem}.md", f'<span class="num">{num}</span><span>{title}</span>')
        for num, title, stem in CHAPTERS
    )
    exemplars_html = ""
    for title, fname, etype in EXEMPLARS:
        src = f"proposal/exemplars/{fname}"
        dot = f'<span class="dot" style="background:currentColor"></span>' if etype else ""
        exemplars_html += link(src, f"{dot}<span>{title}</span>", extra_class=" exemplar-link")

    home_href = rel_href(current_out_dir, "")
    home_active = " active" if current_src == HOME_SRC else ""

    search_index_href = assets_rel + "/search-index.json"
    menu_icon = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">'
                 '<line x1="3" y1="6" x2="21" y2="6" stroke-linecap="round"/>'
                 '<line x1="3" y1="12" x2="21" y2="12" stroke-linecap="round"/>'
                 '<line x1="3" y1="18" x2="21" y2="18" stroke-linecap="round"/></svg>')

    return f'''<button class="menu-btn" data-menu-toggle aria-label="Toggle navigation">{menu_icon}</button>
<aside class="sidebar">
  <div>
    <a class="brand" href="{home_href}">{LOGO_SVG}<span class="brand-word">CKF</span></a>
    <div class="brand-sub">Curated Knowledge Framework</div>
    <div class="brand-tag">A documentation standard</div>
  </div>

  <input type="search" class="search-box" placeholder="Search docs…" data-search-box>
  <div class="search-results" data-search-results></div>

  <nav>
    <a class="nav-link{home_active}" href="{home_href}">Home</a>

    <div>
      <div class="nav-section-label">Guide</div>
      {guide_html}
    </div>

    <div>
      <div class="nav-section-label">Reference</div>
      {reference_html}
    </div>

    <div>
      <div class="nav-section-label">Design rationale</div>
      {overview_html}
      <div class="chapters">{chapters_html}</div>
      <div class="nav-section-label" style="padding-top:10px">Exemplars</div>
      <div class="exemplars">{exemplars_html}</div>
    </div>
  </nav>

  <div class="bottom">
    <button class="theme-toggle" data-theme-toggle type="button">
      <span data-theme-label>Light mode</span><span>toggle</span>
    </button>
    <a class="gh-link" href="https://github.com/sajjadsaharkhan/ckf">github.com/sajjadsaharkhan/ckf ↗</a>
  </div>
</aside>
<script>window.CKF_SEARCH_INDEX_URL = {json.dumps(search_index_href)};</script>'''


def render_home_content(out_dir: str) -> str:
    def href(src: str) -> str:
        return rel_href(out_dir, out_dir_for(src))

    pipeline_strip = "".join(
        f'<div class="stage">'
        f'<span class="doc-badge type-{ptype} stage-circle">{n}</span>'
        f'<div class="stage-label">{label}</div></div>'
        + (f'<div class="connector"></div>' if i < len(PIPELINE_STAGES) - 1 else "")
        for i, (n, label, desc, ptype) in enumerate(PIPELINE_STAGES)
    )

    pipeline_grid = "".join(
        f'<div class="card">'
        f'<div class="card-head"><span class="doc-badge type-{ptype} stage-circle">{n}</span>'
        f'<span>{label}</span></div><p>{desc}</p></div>'
        for n, label, desc, ptype in PIPELINE_STAGES
    )

    type_pills = "".join(
        f'<span class="type-pill doc-badge type-{name}">'
        f'<span class="dot{"" if immutable else " hollow"}"></span>'
        f'<span>{name}</span>'
        + (f'<span class="auto">auto-loaded</span>' if autoloaded else "")
        + "</span>"
        for name, (immutable, autoloaded) in TYPE_FLAGS.items()
    )

    features_grid = "".join(
        f'<div class="card"><span class="swatch doc-badge type-{ptype}"></span>'
        f'<div class="title">{title}</div><div class="text">{text}</div></div>'
        for title, text, ptype in FEATURES
    )

    next_cards = [
        ("Install", "One command, any repository. What gets written and what it detects.", "Charter", "guide/install.md", ICON_INSTALL),
        ("Reference", "The profile and the rule catalogue.", "Rule", "reference/validator-rules.md", ICON_REFERENCE),
        ("Design rationale", "Why every decision was made — and what was rejected, with reasons.", "Domain", "proposal/index.md", ICON_RATIONALE),
        ("Exemplars", "One real, worked example per document type.", "Interface", "proposal/exemplars/index.md", ICON_EXEMPLARS),
    ]
    next_grid = "".join(
        f'<a class="card" href="{href(src)}">'
        f'<div class="icon doc-badge type-{ptype}">{icon}</div>'
        f'<div class="title-row">{title}<span class="arrow">→</span></div>'
        f'<div class="desc">{desc}</div></a>'
        for title, desc, ptype, src, icon in next_cards
    )

    return f'''<div class="home-hero">
  <div class="home-brand">{LOGO_SVG}<div><div class="word">CKF</div><div class="tag">Curated Knowledge Framework</div></div></div>
  <div class="home-kicker">A DOCUMENTATION STANDARD FOR AI-FIRST TEAMS</div>
  <h1>Not everything deserves<br>to be documented.</h1>
  <p class="lede">CKF governs what does: which of eight shapes it takes, how it relates to everything else, and how it ages and dies — checked on every commit, not written on a wiki page and ignored.</p>
  <div class="actions">
    <a class="md-button md-button--primary" href="{href('guide/install.md')}">Get started</a>
    <a class="md-button" href="{href('proposal/index.md')}">Read the design rationale</a>
  </div>
  <div class="pipeline-strip">
    <div class="label">The pipeline, end to end</div>
    <div class="row">{pipeline_strip}</div>
  </div>
</div>

<div class="card-2col">
  <div class="panel doc-badge type-Decision"><div class="icon">{ICON_STARVATION}</div><h3>Starvation</h3><p>{HOME_STARVATION_TEXT}</p></div>
  <div class="panel doc-badge type-Charter"><div class="icon">{ICON_FLOODING}</div><h3>Flooding</h3><p>{HOME_FLOODING_TEXT}</p></div>
</div>

<h2>The pipeline</h2>
<p class="section-sub">Six stages between an observation and an admitted document.</p>
<div class="card-grid pipeline-grid">{pipeline_grid}</div>

<h2>Eight document types</h2>
<p class="section-sub">Each with a distinct mutability, audience, and update trigger — the type badge carries that meaning everywhere it appears.</p>
<div class="type-pills">{type_pills}</div>

<h2>Features</h2>
<div class="card-grid features-grid">{features_grid}</div>

<h2>Next</h2>
<div class="card-grid next-grid">{next_grid}</div>
'''


def render_minitoc(mini: list[tuple[int, str, str]]) -> str:
    if len(mini) < 3:
        return ""
    items = "".join(
        f'<a class="lvl{lvl}" href="#{hid}">{name}</a>'
        for lvl, hid, name in mini
    )
    return f'<aside class="minitoc"><div class="minitoc-label">On this page</div>{items}</aside>'


def render_page(page: dict, body_html: str, mini: list, assets_rel: str) -> str:
    kind = page["kind"]
    template = TEMPLATE_FOR_KIND[kind]
    eyebrow_text = None
    if kind == "chapter":
        eyebrow_text = f'DESIGN RATIONALE · CHAPTER {int(page["chapter_num"])} OF {TOTAL_RATIONALE_SECTIONS}'
    else:
        eyebrow_text = EYEBROW_FOR_KIND.get(kind)

    eyebrow_html = f'<div class="eyebrow">{eyebrow_text}</div>' if eyebrow_text else ""

    badge_html = ""
    if kind == "exemplar" and page.get("exemplar_type"):
        badge_html = f'<div class="doc-meta"><span class="doc-badge type-{page["exemplar_type"]}">{page["exemplar_type"]}</span></div>'

    chapter_nav_html = ""
    if kind == "chapter":
        idx = page["chapter_index"]
        prev_html = "<span class=\"spacer\"></span>"
        next_html = "<span class=\"spacer\"></span>"
        if idx > 0:
            pnum, ptitle, pstem = CHAPTERS[idx - 1]
            prev_html = f'<a href="../{pstem}/">← {ptitle}</a>'
        if idx < len(CHAPTERS) - 1:
            nnum, ntitle, nstem = CHAPTERS[idx + 1]
            next_html = f'<a href="../{nstem}/">{ntitle} →</a>'
        chapter_nav_html = f'<div class="chapter-nav">{prev_html}{next_html}</div>'

    edit_html = f'<div class="page-footer"><a href="{REPO_EDIT_BASE}{page["src"]}">Edit this page on GitHub</a></div>'

    content_class = "content reading" if template == "reading" else "content"
    if kind == "home":
        content_class += " home"
    minitoc_html = render_minitoc(mini) if template == "reading" else ""

    title_tag = ("CKF — A documentation standard for AI-first teams" if kind == "home"
                 else f'{page["title"]} · CKF')

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title_tag}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,500;8..60,600;8..60,700&family=IBM+Plex+Sans:wght@400;500;600;700&family=Fragment+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{assets_rel}/style.css">
</head>
<body>
<div class="layout">
{{sidebar}}
<main>
  <div class="content-wrap">
    <div class="{content_class}">
      {eyebrow_html}
      {badge_html}
      {body_html}
      {chapter_nav_html}
      {edit_html}
    </div>
    {minitoc_html}
  </div>
</main>
</div>
<script src="{assets_rel}/app.js"></script>
</body>
</html>
'''


HEADERLINK_RE = re.compile(r'<a class="headerlink"[^>]*>.*?</a>')
TEXT_TAG_RE = re.compile(r"<[^>]+>")


def excerpt_of(body_html: str) -> str:
    text = HEADERLINK_RE.sub("", body_html)
    text = TEXT_TAG_RE.sub(" ", text)
    text = _html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:160]


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site-dir", default="site")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()

    site_dir = (ROOT / args.site_dir).resolve()
    if site_dir.exists():
        shutil.rmtree(site_dir)
    site_dir.mkdir(parents=True)

    pages = make_pages()
    known_srcs = {p["src"] for p in pages}

    converted = {}
    for p in pages:
        body, ids, mini = convert_page(p["src"])
        converted[p["src"]] = {"body": body, "ids": ids, "mini": mini}

    page_ids = {src: data["ids"] for src, data in converted.items()}
    broken: list[tuple[str, str]] = []

    search_index = []

    for p in pages:
        src = p["src"]
        out_dir = out_dir_for(src)
        out_file = out_file_for(src)
        data = converted[src]

        if out_dir == "":
            assets_rel = "assets"
        else:
            assets_rel = "/".join([".."] * (out_dir.count("/") + 1)) + "/assets"

        if p["kind"] == "home":
            body_rewritten = render_home_content(out_dir)
            excerpt = ("CKF governs what does: which of eight shapes it takes, how it relates to "
                       "everything else, and how it ages and dies.")
        else:
            body_rewritten = rewrite_links(data["body"], src, out_dir, known_srcs, broken)
            excerpt = excerpt_of(data["body"])

        page_html = render_page(p, body_rewritten, data["mini"], assets_rel)
        sidebar_html = render_sidebar({pp["src"]: pp for pp in pages}, src, out_dir, assets_rel)
        page_html = page_html.replace("{sidebar}", sidebar_html)

        dest = site_dir / out_file
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page_html, encoding="utf-8")

        search_index.append({
            "title": p["title"] if p["kind"] != "home" else "Home",
            "url": ("./" if out_dir == "" else out_dir + "/"),
            "excerpt": excerpt,
        })

    validate_anchors(pages, page_ids, broken)

    assets_dir = site_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(THEME_DIR / "style.css", assets_dir / "style.css")
    shutil.copy(THEME_DIR / "app.js", assets_dir / "app.js")
    (assets_dir / "search-index.json").write_text(json.dumps(search_index), encoding="utf-8")

    if broken:
        print(f"::error:: {len(broken)} broken internal link(s)/anchor(s):", file=sys.stderr)
        for src, link in sorted(set(broken)):
            print(f"  {src}: {link}", file=sys.stderr)
        if args.strict:
            return 1
    else:
        print(f"Built {len(pages)} pages into {site_dir} — no broken internal links.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
