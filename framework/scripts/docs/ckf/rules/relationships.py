"""V1xx — typed relationships and the knowledge graph.

Every relationship is authored in exactly one direction; inverses are
generated. That single rule is what stops half-updated pairs, and a lie in
a machine-readable graph is worse than a missing edge because tooling
trusts it.

Relationship semantics are declared in ``profile.yaml`` under
``relationships``, so a project may retire or add an edge type without
touching this module::

    relationships:
      derived_from:
        targets: document        # document | path | test
        source_types: [Rule, Flow, Interface, Runbook]
        target_types: [Decision]
        max: null
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional

from . import ERROR, INFO, WARN, rule

_TEST_REF_RE = re.compile(r"^(?P<path>[^:]+?)(?:::(?P<symbol>[\w.<>\[\]-]+))?$")


def _relationship_fields(ctx, kind: Optional[str] = None) -> Dict[str, dict]:
    return {
        name: config
        for name, config in ctx.profile.relationships.items()
        if kind is None or config.get("targets", "document") == kind
    }


def _skip(doc) -> bool:
    return doc.is_reserved or bool(doc.parse_error) or not doc.type or doc.is_generated


@rule("V100", ERROR, description="Typed relationship targets exist in the bundle")
def v100_targets_exist(doc, ctx):
    if _skip(doc):
        return None
    out = []
    for field, config in _relationship_fields(ctx, "document").items():
        if config.get("derived"):
            continue
        for reference in doc.list_field(field):
            if ctx.corpus.resolve(reference) is None:
                out.append(
                    ctx.violation(
                        "V100", ERROR, doc.rel_path,
                        f"`{field}` names `{reference}`, which is not in the bundle",
                        "Point at an existing document by id or bundle-absolute path. "
                        "Prose may reference the future; the graph may not, because "
                        "tooling acts on the graph.",
                        line=doc.frontmatter_line(field),
                    )
                )
    return out


@rule("V101", ERROR, description="Relationship endpoints have permitted types")
def v101_target_types(doc, ctx):
    if _skip(doc):
        return None
    out = []
    for field, config in _relationship_fields(ctx, "document").items():
        if config.get("derived"):
            continue
        values = doc.list_field(field)
        if not values:
            continue

        sources = config.get("source_types") or []
        if sources and doc.type not in sources:
            out.append(
                ctx.violation(
                    "V101", ERROR, doc.rel_path,
                    f"type {doc.type} may not declare `{field}`",
                    f"`{field}` is authored by: " + ", ".join(sources),
                    line=doc.frontmatter_line(field),
                )
            )
            continue

        targets = config.get("target_types") or []
        if not targets or "*" in targets:
            continue
        for reference in values:
            resolved = ctx.corpus.resolve(reference)
            if resolved is None or resolved.type in targets:
                continue
            out.append(
                ctx.violation(
                    "V101", ERROR, doc.rel_path,
                    f"`{field}` names `{reference}` of type {resolved.type}; "
                    f"permitted: {', '.join(targets)}",
                    f"Point `{field}` at a {'/'.join(targets)} document.",
                    line=doc.frontmatter_line(field),
                )
            )
    return out


@rule("V102", ERROR, scope="corpus", description="The supersession graph is acyclic")
def v102_acyclic(ctx):
    fields = [
        name
        for name, config in ctx.profile.relationships.items()
        if config.get("acyclic")
    ]
    out = []
    for field in fields:
        edges: Dict[str, List[str]] = {}
        for doc in ctx.corpus.concepts:
            targets = []
            for reference in doc.list_field(field):
                resolved = ctx.corpus.resolve(reference)
                if resolved is not None:
                    targets.append(resolved.rel_path)
            edges[doc.rel_path] = targets

        state: Dict[str, int] = {}
        cycle: List[str] = []

        def visit(node: str, trail: List[str]) -> bool:
            if state.get(node) == 1:
                cycle.extend(trail[trail.index(node):] + [node])
                return True
            if state.get(node) == 2:
                return False
            state[node] = 1
            for neighbour in edges.get(node, []):
                if visit(neighbour, trail + [node]):
                    return True
            state[node] = 2
            return False

        for node in edges:
            if state.get(node) is None and visit(node, []):
                out.append(
                    ctx.violation(
                        "V102", ERROR, cycle[0] if cycle else node,
                        f"`{field}` forms a cycle: " + " → ".join(cycle),
                        f"Break the cycle. `{field}` expresses time, and time does not "
                        "loop.",
                    )
                )
                break
    return out


@rule("V103", ERROR, description="Capped relationships stay within their cap")
def v103_cardinality(doc, ctx):
    if _skip(doc):
        return None
    out = []
    for field, config in ctx.profile.relationships.items():
        cap = config.get("max")
        if cap in (None, ""):
            continue
        values = doc.list_field(field)
        if len(values) <= int(cap):
            continue
        out.append(
            ctx.violation(
                "V103", ERROR, doc.rel_path,
                f"`{field}` has {len(values)} entries, maximum {cap}",
                config.get("cap_fix")
                or f"Keep the {cap} that matter. An uncapped weak relationship becomes a "
                   "dumping ground: everything relates to everything and the field stops "
                   "carrying information.",
                line=doc.frontmatter_line(field),
            )
        )
    return out


@rule("V104", ERROR, description="Source path anchors exist at HEAD")
def v104_code_paths(doc, ctx):
    if _skip(doc):
        return None
    repo_root = ctx.profile.repo_root
    out = []
    for field, config in _relationship_fields(ctx, "path").items():
        for reference in doc.list_field(field):
            target = str(reference).split("::", 1)[0]
            if not target or target.startswith(("http://", "https://")):
                continue
            if os.path.exists(os.path.join(repo_root, target)):
                continue
            out.append(
                ctx.violation(
                    "V104", ERROR, doc.rel_path,
                    f"`{field}` names `{target}`, which does not exist",
                    "Update the anchor, or delete the document if the thing it describes "
                    "is gone. Point at the most stable path that is still specific — a "
                    "directory survives refactors, a method signature does not.",
                    line=doc.frontmatter_line(field),
                )
            )
    return out


@rule("V105", ERROR, description="Verifying tests exist and contain the named symbol")
def v105_verified_by(doc, ctx):
    if _skip(doc):
        return None
    repo_root = ctx.profile.repo_root
    out = []
    for field, config in _relationship_fields(ctx, "test").items():
        for reference in doc.list_field(field):
            match = _TEST_REF_RE.match(str(reference).strip())
            if not match:
                continue
            path = match.group("path")
            symbol = match.group("symbol")
            full = os.path.join(repo_root, path)
            if not os.path.exists(full):
                out.append(
                    ctx.violation(
                        "V105", ERROR, doc.rel_path,
                        f"`{field}` names `{path}`, which does not exist",
                        "Point at a test that exists, or write it. This is the only edge "
                        "in the graph that fails on its own.",
                        line=doc.frontmatter_line(field),
                    )
                )
                continue
            if not symbol:
                continue
            try:
                with open(full, "r", encoding="utf-8", errors="replace") as handle:
                    content = handle.read()
            except OSError:
                continue
            if not re.search(r"\b" + re.escape(symbol) + r"\b", content):
                out.append(
                    ctx.violation(
                        "V105", ERROR, doc.rel_path,
                        f"`{field}` names `{path}::{symbol}` but that symbol is not in the file",
                        "The test was renamed or deleted. Update the reference, or restore "
                        "the assertion — a documented claim with no live test is a claim "
                        "nobody is checking.",
                        line=doc.frontmatter_line(field),
                    )
                )
    return out


@rule("V106", ERROR, description="Derived status fields agree with lifecycle state")
def v106_status_agreement(doc, ctx):
    if _skip(doc):
        return None
    out = []
    for field, config in ctx.profile.relationships.items():
        implies = config.get("implies_status")
        if not implies:
            continue
        has_value = bool(doc.list_field(field))
        matches_status = doc.status == implies
        if has_value and not matches_status:
            out.append(
                ctx.violation(
                    "V106", ERROR, doc.rel_path,
                    f"`{field}` is set but `status` is `{doc.status}`, not `{implies}`",
                    f"Set `status: {implies}`, or clear `{field}`. Run "
                    "scripts/docs/supersede.py rather than editing either by hand.",
                    line=doc.frontmatter_line(field),
                )
            )
        elif matches_status and not has_value:
            out.append(
                ctx.violation(
                    "V106", ERROR, doc.rel_path,
                    f"`status: {implies}` but `{field}` is empty",
                    f"Populate `{field}` with the document that replaced this one. A dead "
                    "document that does not say what replaced it is a dead end.",
                    line=doc.frontmatter_line("status"),
                )
            )
    return out


@rule("V107", WARN, description="Prose link targets exist")
def v107_prose_links(doc, ctx):
    out = []
    for link in doc.links:
        resolved = ctx.corpus.resolve_link(doc, link.target)
        if resolved is None:
            continue
        if not resolved.endswith(".md"):
            candidate = os.path.join(ctx.profile.repo_root, resolved)
            if os.path.exists(candidate):
                continue
        if ctx.corpus.path_exists_in_bundle(resolved):
            continue
        out.append(
            ctx.violation(
                "V107", WARN, doc.rel_path,
                f"prose link target `/{resolved}` does not exist",
                "Either write the document, or drop the link. A forward reference is "
                "legitimate; a permanent one is a promise nobody kept.",
                line=link.line,
            )
        )
    return out


@rule("V108", WARN, scope="corpus", description="Non-exempt documents have inbound edges")
def v108_orphans(ctx):
    out = []
    for doc in ctx.corpus.concepts:
        if _skip(doc) or doc.status in ("deprecated", "superseded", "draft"):
            continue
        config = ctx.profile.type_config(doc.type)
        if config is None or config.get("orphan_exempt", False):
            continue
        if ctx.corpus.inbound(doc):
            continue
        out.append(
            ctx.violation(
                "V108", WARN, doc.rel_path,
                "no document references this one",
                "Either it was written speculatively, or the thing it describes was "
                "deleted. Link it from the document that should mention it, or archive it.",
            )
        )
    return out


@rule("V109", WARN, scope="corpus", description="Documents derived from a superseded parent")
def v109_superseded_parent(ctx):
    fields = [
        name
        for name, config in ctx.profile.relationships.items()
        if config.get("review_on_target_superseded")
    ]
    out = []
    for doc in ctx.corpus.concepts:
        if _skip(doc) or doc.status != "active":
            continue
        for field in fields:
            for reference in doc.list_field(field):
                target = ctx.corpus.resolve(reference)
                if target is None or target.status != "superseded":
                    continue
                replacement = ", ".join(target.list_field("superseded_by")) or "an unnamed document"
                out.append(
                    ctx.violation(
                        "V109", WARN, doc.rel_path,
                        f"`{field}` points at {reference}, which was superseded by {replacement}",
                        "Review this document against the new decision, then update or "
                        "deprecate it. Instructing code to follow a reversed policy is how "
                        "a corpus becomes actively harmful.",
                        line=doc.frontmatter_line(field),
                    )
                )
    return out
