"""V4xx — generated artefacts and write protection.

Provenance is an attribute, not a type. ``authored_by: generated`` plus a
``source_of_truth`` is what distinguishes a derived artefact from an
abandoned one, and three layers defend it: a PreToolUse deny at runtime,
these rules at commit time, and the regeneration diff in CI.

Layers one and two are convenience and fast feedback. Layer three is the
guarantee, because it catches edits made outside the agent entirely.
"""

from __future__ import annotations

import os

from . import ERROR, INFO, WARN, rule


@rule("V400", ERROR, description="Write-protected files declare generated provenance")
def v400_protected_is_generated(doc, ctx):
    # Reserved files (index.md, log.md) are generated but carry no frontmatter
    # to say so — OKF forbids it. Their protection is enforced by the hook and
    # by the regeneration diff instead.
    if doc.is_reserved:
        return None
    if doc.parse_error or not ctx.profile.is_write_protected(doc.rel_path):
        return None
    config = ctx.type_config(doc)
    if config is not None and config.immutable_body:
        # Protected for immutability, not provenance.
        return None
    if doc.field("authored_by") == "generated":
        return None
    return ctx.violation(
        "V400", ERROR, doc.rel_path,
        "file is write-protected but is not marked `authored_by: generated`",
        "Either mark it generated and name its `source_of_truth`, or remove it from "
        "`write_protected_globs` in profile.yaml.",
        line=doc.frontmatter_line("authored_by"),
    )


@rule("V401", ERROR, description="Generated documents name their source of truth")
def v401_source_of_truth(doc, ctx):
    if doc.parse_error or doc.field("authored_by") != "generated":
        return None
    if doc.field("source_of_truth"):
        return None
    declared = ctx.profile.source_of_truth(doc.rel_path)
    return ctx.violation(
        "V401", ERROR, doc.rel_path,
        "generated document has no `source_of_truth`",
        (f"Add `source_of_truth: \"{declared}\"`." if declared else
         "Add `source_of_truth:` naming the command or file that produces this "
         "artefact.") + " Without it, a generated document is indistinguishable from "
        "an abandoned one.",
        line=doc.frontmatter_line("authored_by"),
    )


@rule("V403", ERROR, description="Generated provenance only inside protected paths")
def v403_generated_outside_protection(doc, ctx):
    if doc.parse_error or doc.field("authored_by") != "generated":
        return None
    if ctx.profile.is_write_protected(doc.rel_path):
        return None
    return ctx.violation(
        "V403", ERROR, doc.rel_path,
        "`authored_by: generated` on a file that is not write-protected",
        "Either add its path to `write_protected_globs`, or set the real provenance. "
        "Marking a hand-written file as generated dodges review, which is the inverse "
        "mistake and the more damaging one.",
        line=doc.frontmatter_line("authored_by"),
    )


@rule("V404", ERROR, scope="corpus", description="Every declared generated artefact exists")
def v404_declared_generated_present(ctx):
    out = []
    for entry in ctx.profile.generated:
        rel = str(entry.get("path", ""))
        if not rel:
            continue
        if entry.get("optional"):
            continue
        if ctx.corpus.path_exists_in_bundle(rel):
            continue
        out.append(
            ctx.violation(
                "V404", ERROR, rel,
                "declared as a generated artefact but the file does not exist",
                f"Run `{entry.get('source_of_truth', 'make docs')}`, or remove the entry "
                "from `generated` in profile.yaml.",
            )
        )
    return out


@rule("V405", WARN, description="Authored documents do not restate generated content")
def v405_no_restatement(doc, ctx):
    if doc.parse_error or not doc.type or doc.field("authored_by") == "generated":
        return None
    config = ctx.type_config(doc)
    if config is None:
        return None
    patterns = config.check("forbid_generated_restatement")
    if not patterns:
        return None
    import re

    out = []
    body = doc.body
    for entry in patterns if isinstance(patterns, list) else [patterns]:
        pattern = entry.get("pattern") if isinstance(entry, dict) else str(entry)
        try:
            match = re.search(str(pattern), body, re.IGNORECASE | re.MULTILINE)
        except re.error:
            continue
        if not match:
            continue
        out.append(
            ctx.violation(
                "V405", WARN, doc.rel_path,
                (entry.get("message") if isinstance(entry, dict) else None)
                or f"body restates generated content ({match.group(0)[:50]!r})",
                (entry.get("fix") if isinstance(entry, dict) else None)
                or "Structure is generated; meaning is authored. Link to the generated "
                   "artefact instead of copying it — a hand-copied schema is a time bomb.",
            )
        )
    return out


@rule("V402", ERROR, scope="corpus", group="regen",
      description="Regeneration produces no diff")
def v402_regeneration_diff(ctx):
    """Only meaningful when the caller has already regenerated (genindex --check)."""
    stale = ctx.option("stale_generated", [])
    out = []
    for rel in stale:
        out.append(
            ctx.violation(
                "V402", ERROR, rel,
                "committed content differs from freshly generated output",
                f"Run `{ctx.profile.source_of_truth(rel) or 'make docs'}` and commit the "
                "result. This is the layer that actually guarantees correctness, because "
                "it catches edits made outside the agent entirely.",
            )
        )
    return out
