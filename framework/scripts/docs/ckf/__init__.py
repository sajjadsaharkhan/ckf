"""CKF — Curated Knowledge Framework runtime.

This package is vendored into the target repository by the CKF bootstrap so
that validation runs in CI with no installation step and no network access.
It is stdlib-only; PyYAML is used when importable and a bundled parser
covers the supported subset otherwise.

Every parameter the runtime uses comes from ``.docmeta/profile.yaml``. No
module here hard-codes a type name, heading, field, band, or threshold,
which is what makes ``affected_set = validate(new_profile) −
validate(old_profile)`` a computation rather than an audit.

Entry points live one directory up: ``validate.py``, ``genindex.py``,
``drift.py``, ``audit.py``, ``migrate.py``, ``supersede.py``.
"""

from __future__ import annotations

__version__ = "1.0.0"

FRAMEWORK_NAME = "CKF"

__all__ = ["__version__", "FRAMEWORK_NAME"]
