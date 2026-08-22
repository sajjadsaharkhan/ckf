"""V2xx — granularity.

Every rule here is INFO or WARN by construction. Granularity never blocks,
because the fix always needs judgment: out-of-band length might mean split,
might mean the document is genuinely large, might mean nothing. These rules
exist to *trigger a claim count*, not to make the decision.

``granularity_exception`` in frontmatter downgrades the length findings and
prints the stated reason, which is how P5 ("one document, one thing you can
be wrong about") outranks a mechanical band.
"""

from __future__ import annotations

import os
from typing import List

from ..similarity import build_index, overlap
from . import ERROR, INFO, WARN, rule


def _skip(doc) -> bool:
    return doc.is_reserved or bool(doc.parse_error) or not doc.type or doc.is_generated


@rule("V200", INFO, description="Length is within the type's band")
def v200_length_band(doc, ctx):
    if _skip(doc):
        return None
    config = ctx.type_config(doc)
    if config is None:
        return None
    band = config.length
    if not band:
        return None
    length = doc.length(config.length_counts)
    minimum = band.get("min")
    maximum = band.get("max")
    exception = doc.field("granularity_exception")

    if minimum is not None and length < int(minimum):
        return ctx.violation(
            "V200", INFO, doc.rel_path,
            f"{length} lines, below the {doc.type} band ({minimum}–{maximum})",
            "Either it is a fragment that belongs inside another document, or it has "
            "not been finished. Run the falsification test before splitting hairs.",
        )
    if maximum is not None and length > int(maximum):
        if exception:
            return ctx.violation(
                "V200", INFO, doc.rel_path,
                f"{length} lines, above the {doc.type} band ({minimum}–{maximum}) — "
                f"exception recorded: {exception}",
                "No action needed. The band is a smell; the recorded exception says a "
                "human already ran the claim count.",
            )
        return ctx.violation(
            "V200", INFO, doc.rel_path,
            f"{length} lines, above the {doc.type} band ({minimum}–{maximum})",
            "Count the claims. If this document is wrong, can you say what is wrong in "
            "one sentence with no `and`? If not, split it. If yes, add "
            "`granularity_exception:` explaining why the band does not apply.",
        )
    return None


@rule("V201", INFO, description="Length is close to the category median")
def v201_category_median(doc, ctx):
    if _skip(doc) or doc.field("granularity_exception"):
        return None
    config = ctx.type_config(doc)
    if config is None:
        return None
    median = ctx.corpus.category_median_length(doc.type)
    if not median:
        return None
    length = doc.length(config.length_counts)
    low = median * float(ctx.profile.threshold("median_band_low", 0.5))
    high = median * float(ctx.profile.threshold("median_band_high", 2.0))
    if low <= length <= high:
        return None
    return ctx.violation(
        "V201", INFO, doc.rel_path,
        f"{length} lines against a {doc.type} median of {median:.0f} "
        f"(band {low:.0f}–{high:.0f})",
        "Compare it against the category exemplar. Documents may differ in length; they "
        "should not differ in altitude.",
    )


@rule("V203", WARN, scope="corpus", group="similarity",
      description="Descriptions are not near-duplicates of a sibling's")
def v203_duplicate_descriptions(ctx):
    threshold = float(ctx.profile.threshold("duplicate_similarity_warn", 0.82))
    docs = [
        doc for doc in ctx.corpus.concepts
        if not _skip(doc) and doc.description.strip() and doc.status == "active"
    ]
    if len(docs) < 2:
        return None

    backend = str(ctx.profile.threshold("similarity_backend", "lexical"))
    index, note = build_index([doc.description for doc in docs], backend)
    if note:
        ctx.note(note)

    out = []
    for left, right, score in index.pairs_above(threshold):
        first, second = docs[left], docs[right]
        if first.type != second.type:
            continue
        out.append(
            ctx.violation(
                "V203", WARN, first.rel_path,
                f"`description` is {score:.2f} similar to /{second.rel_path}",
                "Read both. If they cover the same claim-set, merge them; if they do not, "
                "the descriptions are lying about at least one of them.",
                line=first.frontmatter_line("description"),
            )
        )
    return out


@rule("V204", WARN, description="Document is not below the type minimum")
def v204_undersized(doc, ctx):
    if _skip(doc):
        return None
    config = ctx.type_config(doc)
    if config is None or config.get("merge_exempt", False):
        return None
    band = config.length
    minimum = band.get("min") if band else None
    if minimum is None:
        return None
    length = doc.length(config.length_counts)
    if length >= int(minimum) or doc.field("granularity_exception"):
        return None
    return ctx.violation(
        "V204", WARN, doc.rel_path,
        f"{length} lines, under the {doc.type} minimum of {minimum}",
        "A document this short usually cannot be understood without its neighbour, which "
        "is over-splitting. Merge it into the document a reader would open alongside it.",
    )


@rule("V205", WARN, scope="corpus", description="Document is not a graph leaf with a single tie")
def v205_weak_attachment(ctx):
    out = []
    for doc in ctx.corpus.concepts:
        if _skip(doc) or doc.status != "active":
            continue
        config = ctx.profile.type_config(doc.type)
        if config is None or config.get("merge_exempt", False) or config.get("orphan_exempt", False):
            continue
        inbound = ctx.corpus.inbound(doc)
        outbound = ctx.corpus.outbound(doc)
        if inbound or len(outbound) != 1:
            continue
        target = next(iter(outbound))
        out.append(
            ctx.violation(
                "V205", WARN, doc.rel_path,
                f"nothing references this document and it points only at /{target}",
                "This is the shape of an over-split document: it cannot be understood "
                "without its one sibling. Consider merging it into /" + target + ".",
            )
        )
    return out


@rule("V206", INFO, description="Source anchors point at a single coherent subtree")
def v206_disjoint_anchors(doc, ctx):
    if _skip(doc):
        return None
    anchors = [str(path).split("::", 1)[0] for path in doc.list_field("code")]
    if len(anchors) < 2:
        return None
    roots = {path.strip("/").split("/")[0] for path in anchors if path.strip("/")}
    subtrees = {"/".join(path.strip("/").split("/")[:2]) for path in anchors if path.strip("/")}
    if len(roots) <= 1 and len(subtrees) <= 1:
        return None
    return ctx.violation(
        "V206", INFO, doc.rel_path,
        f"`code` spans {len(subtrees)} disjoint subtrees: " + ", ".join(sorted(subtrees)),
        "Different sections anchored to different subtrees usually have different natural "
        "update triggers, which guarantees the document is permanently half-stale. Check "
        "whether this is two documents.",
        line=doc.frontmatter_line("code"),
    )


@rule("V207", INFO, description="Sections share vocabulary with each other")
def v207_section_cohesion(doc, ctx):
    if _skip(doc):
        return None
    config = ctx.type_config(doc)
    if config is None or not config.get("check_section_cohesion", False):
        return None
    minimum_words = int(ctx.profile.threshold("section_cohesion_min_words", 60))
    from ..document import normalise_heading

    required = {normalise_heading(name) for name in config.required_headings}
    sections = []
    for section in doc.sections:
        if section.heading.level != 2:
            continue
        # Required sections cover different ASPECTS of one subject by design;
        # low overlap between them is correct. This check targets accretion:
        # extra sections that turned out to be a second subject.
        if normalise_heading(section.heading.text) in required:
            continue
        prose = " ".join(text for _, text in section.prose_lines())
        if len(prose.split()) >= minimum_words:
            sections.append((section, prose))
    if len(sections) < 2:
        return None
    floor = float(ctx.profile.threshold("section_overlap_min", 0.15))
    worst = None
    for index in range(len(sections)):
        for other in range(index + 1, len(sections)):
            score = overlap(sections[index][1], sections[other][1])
            if worst is None or score < worst[0]:
                worst = (score, sections[index][0], sections[other][0])
    if worst is None or worst[0] >= floor:
        return None
    score, first, second = worst
    return ctx.violation(
        "V207", INFO, doc.rel_path,
        f"`## {first.heading.text}` and `## {second.heading.text}` share {score:.0%} of "
        "their vocabulary",
        "Two sections with almost nothing in common are usually two documents. Confirm "
        "with the falsification test before splitting.",
        line=second.heading.line,
    )
