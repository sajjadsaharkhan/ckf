#!/usr/bin/env python3
"""Build a throwaway repository containing the reference exemplars.

The reference exemplars must pass CKF's own validator. If they do not, they
are teaching every future document to be wrong — which is exactly the
failure the exemplar system exists to prevent.

    python tests/build_fixture.py /tmp/ckf-fixture
    python /tmp/ckf-fixture/scripts/docs/validate.py --all
"""

from __future__ import annotations

import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAMEWORK = os.path.join(ROOT, "framework")

#: reference file  ->  bundle-relative destination
PLACEMENT = {
    "charter": "charter.md",
    "decision": "decisions/0007-lazy-expiry.md",
    "rule": "rules/persistence.md",
    "domain": "domain/capacity/tenant-capacity.md",
    "flow": "flows/authorize-request.md",
    "term": "language/reservation.md",
    "interface": "interfaces/entitlement-service.md",
    "runbook": "operations/capacity-not-released.md",
}

#: source and test files the exemplars anchor to, created as stubs
STUBS = [
    "src/persistence/__init__.py",
    "src/domain/capacity/__init__.py",
    "src/api/handlers/authorize.py",
    "src/integration/entitlement/__init__.py",
    "tests/domain/capacity/test_ceiling.py",
    "tests/domain/capacity/test_reconciliation.py",
    "tests/domain/capacity/test_lifecycle.py",
    "tests/integration/test_authorize_flow.py",
]

STUB_SYMBOLS = {
    "tests/domain/capacity/test_ceiling.py": [
        "test_concurrent_authorisations_respect_ceiling",
        "test_release_beyond_held_is_rejected",
    ],
    "tests/domain/capacity/test_reconciliation.py": ["test_held_matches_live_reservations"],
    "tests/domain/capacity/test_lifecycle.py": ["test_closed_account_holds_nothing"],
    "tests/integration/test_authorize_flow.py": [
        "test_concurrent_partial_headroom",
        "test_idempotent_replay",
        "test_entitlement_outage_fails_closed",
        "test_expired_reservation_frees_capacity",
    ],
}

SUBSTITUTIONS = {
    "CKF_VERSION": "1.0.0",
    "INSTALL_DATE": "2026-01-14",
    "BUNDLE_ROOT": "docs",
    "PROJECT_NAME": "Capacity Service",
    "PROJECT_DESCRIPTION": "Reference fixture built from the CKF exemplars.",
    "LANGUAGE": "python",
    "SOURCE_DIRS": "[src]",
    "TEST_DIRS": "[tests]",
    "ENFORCEMENT_MECHANISMS": "[ruff, mypy, pytest, import-linter]",
    "CONTEXT_TAGS": "[core, platform, cross-context]",
    "EXTRA_GENERATED": "",
    "ENABLE_CHARTER": "true",
    "ENABLE_DECISION": "true",
    "ENABLE_RULE": "true",
    "ENABLE_DOMAIN": "true",
    "ENABLE_FLOW": "true",
    "ENABLE_TERM": "true",
    "ENABLE_INTERFACE": "true",
    "ENABLE_RUNBOOK": "true",
}


def build(target: str) -> None:
    if os.path.exists(target):
        shutil.rmtree(target)
    os.makedirs(target)

    shutil.copytree(os.path.join(FRAMEWORK, "scripts"), os.path.join(target, "scripts"))

    docmeta = os.path.join(target, ".docmeta")
    os.makedirs(docmeta)
    shutil.copytree(
        os.path.join(FRAMEWORK, "docmeta", "reference"), os.path.join(docmeta, "reference")
    )
    shutil.copytree(
        os.path.join(FRAMEWORK, "docmeta", "templates"),
        os.path.join(docmeta, "templates"),
        dirs_exist_ok=True,
    ) if os.path.isdir(os.path.join(FRAMEWORK, "docmeta", "templates")) else None

    with open(os.path.join(FRAMEWORK, "docmeta", "profile.template.yaml"), encoding="utf-8") as fh:
        profile = fh.read()
    for key, value in SUBSTITUTIONS.items():
        profile = profile.replace("{{" + key + "}}", value)
    # The fixture promotes every reference exemplar to a live document.
    for name, destination in PLACEMENT.items():
        profile = profile.replace(f'"reference:{name}"', f'"{destination[:-3]}"')
    with open(os.path.join(docmeta, "profile.yaml"), "w", encoding="utf-8") as fh:
        fh.write(profile)

    for name, destination in PLACEMENT.items():
        source = os.path.join(FRAMEWORK, "docmeta", "reference", f"{name}.md")
        full = os.path.join(target, "docs", destination)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        shutil.copyfile(source, full)

    for stub in STUBS:
        full = os.path.join(target, stub)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        body = ["# fixture stub\n"]
        for symbol in STUB_SYMBOLS.get(stub, []):
            body.append(f"\n\ndef {symbol}():\n    assert True\n")
        with open(full, "w", encoding="utf-8") as fh:
            fh.write("".join(body))

    with open(os.path.join(target, "docs", "log.md"), "w", encoding="utf-8") as fh:
        fh.write("# Change history\n\n## 2026-01-14\n\n- Bundle created from the CKF reference exemplars.\n")

    os.makedirs(os.path.join(target, "docs", "generated"), exist_ok=True)
    print(f"fixture built at {target}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ckf-fixture")
