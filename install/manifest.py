"""What the installer places, where, and in which phase.

Phases mirror the implementation plan. Each delivers value alone and the early
ones are reversible, which is why ``--phase`` exists at all: Phase 1 (bundle,
profile, validator, CI gate) is the highest-leverage piece and is worth
installing even if nothing else is adopted.

Installing Phase 3 (the admission command) without Phase 1 is worse than
installing nothing: it produces an agent writing documentation at speed with
nothing to check it against.
"""

from __future__ import annotations

from typing import Dict, List, NamedTuple, Optional


class Item(NamedTuple):
    source: Optional[str]      # path under framework/, or None for a generated file
    target: str                # path relative to the target repository root
    phase: int
    kind: str                  # copy | template | tree | generated | merge | dir
    executable: bool = False
    overwrite: bool = True     # False = never touch an existing file
    description: str = ""


PHASE_NAMES = {
    0: "Baseline audit worksheet",
    1: "Bundle, profile, validator, CI gate",
    2: "Templates, reference exemplars, adoption migration",
    3: "The /doc admission command and rejection log",
    4: "Hooks, doc-reviewer subagent, drift detection",
    5: "Governance: audit and migration commands",
}

PHASE_NOTES = {
    1: "Highest leverage. A data-driven validator with a CI gate makes every "
       "later addition cheap, and it is worth doing even if you adopt nothing else.",
    3: "Do not install this without Phase 1. An admission command with nothing to "
       "validate its output against degrades into a model writing whatever it likes.",
    4: "The blocking Stop hook is optional — CI is the real guarantee. Teams that "
       "find it intrusive should keep the per-file validator and drop the rest.",
}


def build(bundle_root: str, ci: Optional[str], enabled_types: List[str]) -> List[Item]:
    """Assemble the manifest for one installation."""
    items: List[Item] = []

    # ---- Phase 1: the bundle and the runtime --------------------------------
    items.append(Item(None, f"{bundle_root}/", 1, "dir", description="bundle root"))
    for type_dir in _type_dirs(enabled_types):
        items.append(Item(None, f"{bundle_root}/{type_dir}/", 1, "dir"))
    items.append(Item(None, f"{bundle_root}/generated/", 1, "dir"))

    items.append(
        Item("bundle/log.md", f"{bundle_root}/log.md", 1, "template", overwrite=False,
             description="curated change history")
    )
    items.append(
        Item("docmeta/profile.template.yaml", ".docmeta/profile.yaml", 1, "template",
             overwrite=False, description="THE KEYSTONE — human-owned")
    )
    items.append(
        Item("scripts/docs", "scripts/docs", 1, "tree",
             description="validator, generator, drift, audit, migrate, supersede")
    )

    if ci == "github":
        items.append(
            Item("ci/github/ckf-docs.yml", ".github/workflows/ckf-docs.yml", 1, "template",
                 description="blocking + advisory CI jobs")
        )
    elif ci == "gitlab":
        items.append(
            Item("ci/gitlab/ckf-docs.yml", ".gitlab/ci/ckf-docs.yml", 1, "template",
                 description="blocking + advisory CI jobs (include from .gitlab-ci.yml)")
        )

    # ---- Phase 2: what documents are judged against ------------------------
    items.append(
        Item("docmeta/templates", ".docmeta/templates", 2, "tree",
             description="one skeleton per type")
    )
    items.append(
        Item("docmeta/reference", ".docmeta/reference", 2, "tree",
             description="reference exemplars, in a neutral domain")
    )
    items.append(
        Item("docmeta/migrations/0001-adopt-ckf.md",
             ".docmeta/migrations/0001-adopt-ckf.md", 2, "template", overwrite=False,
             description="the adoption migration")
    )

    # ---- Phase 3: admission ------------------------------------------------
    items.append(
        Item("claude/commands/doc.md", ".claude/commands/doc.md", 3, "copy",
             description="/doc — value before routing")
    )
    items.append(
        Item("claude/skills/ckf/SKILL.md", ".claude/skills/ckf/SKILL.md", 3, "copy",
             description="admission discipline, loaded without a slash command")
    )
    items.append(
        Item("claude/skills/ckf-authoring/SKILL.md",
             ".claude/skills/ckf-authoring/SKILL.md", 3, "copy",
             description="how to write each type")
    )
    items.append(
        Item(None, ".docmeta/rejections.jsonl", 3, "generated", overwrite=False,
             description="append-only admission log — committed, it is a shared asset")
    )
    items.append(
        Item("claude-md-block.md", "CLAUDE.md", 3, "merge",
             description="the documentation contract block")
    )

    # ---- Phase 4: enforcement and detection --------------------------------
    items.append(
        Item("claude/hooks", ".claude/hooks", 4, "tree", executable=True,
             description="deny, validate, brief, track")
    )
    items.append(
        Item("claude/agents/doc-reviewer.md", ".claude/agents/doc-reviewer.md", 4, "copy",
             description="the fresh-context reviewer")
    )
    items.append(
        Item("claude/commands/doc-review.md", ".claude/commands/doc-review.md", 4, "copy",
             description="/doc-review")
    )
    items.append(
        Item("claude/settings.ckf.json", ".claude/settings.json", 4, "merge",
             description="hook configuration, merged into whatever is there")
    )

    # ---- Phase 5: governance ----------------------------------------------
    items.append(
        Item("claude/commands/doc-audit.md", ".claude/commands/doc-audit.md", 5, "copy",
             description="/doc-audit")
    )
    items.append(
        Item("claude/commands/doc-migrate.md", ".claude/commands/doc-migrate.md", 5, "copy",
             description="/doc-migrate")
    )
    items.append(
        Item("claude/skills/ckf-governance/SKILL.md",
             ".claude/skills/ckf-governance/SKILL.md", 5, "copy",
             description="health, drift, migration, exemplar replacement")
    )

    return items


def _type_dirs(enabled_types: List[str]) -> List[str]:
    """Directories to create, in the order a reader would meet them."""
    mapping = {
        "Decision": "decisions",
        "Rule": "rules",
        "Domain": "domain",
        "Flow": "flows",
        "Term": "language",
        "Interface": "interfaces",
        "Runbook": "operations",
    }
    return [mapping[name] for name in mapping if name in enabled_types]


def phase0_items(bundle_root: str) -> List[Item]:
    return [
        Item("bundle/phase0-inventory.md", ".docmeta/phase0-inventory.md", 0, "template",
             overwrite=False, description="inventory of pre-existing documentation")
    ]
