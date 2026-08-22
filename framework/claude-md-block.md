<!-- CKF:BEGIN — managed by the CKF installer. Edit above or below, not inside. -->
## Documentation contract (CKF)

- `{{BUNDLE_ROOT}}/` owns WHY and invariants. Tests own exact behaviour. Code owns HOW.
- Before implementing in a bounded context, read `{{BUNDLE_ROOT}}/domain/<context>/index.md`.
- **Do not create documentation directly. Run `/doc`** — it evaluates value before
  type, and most candidates correctly become a test, a comment, a commit message,
  or an analyzer. A rejection with a named destination is the expected outcome.
- Never restate a rule from `{{BUNDLE_ROOT}}/rules/` in a code comment. Reference its id.
- Never edit `{{BUNDLE_ROOT}}/generated/**`, any `index.md`, or an existing
  `{{BUNDLE_ROOT}}/decisions/*.md`. All are machine-owned.
- Never edit `.docmeta/profile.yaml`, `.docmeta/templates/`, or `.docmeta/reference/`.
  They define the framework; if a standard is wrong, say so rather than changing it.
- Propose documentation diffs. Never commit them without approval.
- Bump a document's `timestamp` only for a significant change — never for a typo,
  and never to silence a decay warning without verifying the content first.

Commands: `/doc` (admit) · `/doc-review` (cold review) · `/doc-audit` (health) ·
`/doc-migrate` (framework change).
<!-- CKF:END -->
