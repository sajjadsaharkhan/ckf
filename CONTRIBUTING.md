# Contributing

## Running the tests

```bash
python3 tests/test_ckf.py     # no dependencies
pytest tests/                 # also works, if you have it
```

The suite verifies the things CKF claims about itself: that the reference
exemplars pass their own validator, that index generation is idempotent, that
installation is idempotent and never clobbers a local edit, and — most
importantly — that changing `profile.yaml` changes the validator's output with
no code change.

## Building the docs

```bash
python3 -m venv .venv-docs && .venv-docs/bin/pip install -r requirements-docs.txt
.venv-docs/bin/python docs_site/build.py --site-dir site           # writes site/
.venv-docs/bin/python docs_site/build.py --site-dir site --strict  # what CI runs
```

`docs_site/build.py` is a small hand-written static-site generator (see that
file) — it replaced MkDocs. `--strict` is not optional. The proposal contains
51 anchored cross-links, and the build fails on any internal link or `#anchor`
that does not resolve. If it fails, fix the link or the heading — never drop
`--strict` to make it pass.

## Changing the framework

Two rules matter more than the rest.

**Prefer a new check *kind* over a hard-coded rule.** Rules live in
`framework/scripts/docs/ckf/rules/`. Anything that names a document type in
control flow breaks the property the whole framework rests on: that
`affected = validate(new_profile) − validate(old_profile)` is a computation.
Add the kind to `CHECK_KINDS` in `profile.py` and document its shape in
`docs/reference/profile.md`.

**Every ERROR needs a stated fix.** A violation whose fix cannot be written down
must not be an ERROR — it is a WARN. That line is what makes it safe for a hook
to block on an error, and it is why agents can satisfy CKF's gates.

## Changing the reference exemplars

They live in `framework/docmeta/reference/` and are deliberately set in a
neutral domain so nothing is copied by accident. Whatever you change must still
pass `python3 tests/test_ckf.py`, which validates them against the shipped
profile — an exemplar that fails validation teaches every future document to be
wrong.
