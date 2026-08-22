---
type: Runbook
id: RUN-capacity-not-released
title: Capacity not released after operations complete
description: Tenants are reported at their ceiling while no operations are actually in flight.
status: active
authored_by: human
tags: [core, lifecycle]
timestamp: 2026-01-14T00:00:00Z
related: [/flows/authorize-request.md]
owner: platform-team
---

<!--
CKF REFERENCE EXEMPLAR — Runbook.

Read it for four things:
  1. It is named after the SYMPTOM, because that is what the on-call engineer
     has at 3am. Not "reservation lifecycle", not "troubleshooting capacity".
  2. `Confirm` comes before `Procedure`. Half of all pages are something else.
  3. Every step has the EXACT command. A step that says "check the reservation
     table" is not actionable.
  4. `Do not` names the tempting action that makes it worse. This is the
     section that saves the incident.

One symptom per document, strictly. "Troubleshooting" as a document is the
anti-pattern this type exists to prevent: multi-symptom guides accumulate
unrelated content until nobody can find the three lines they need.

This type decays on a 90-day clock. A runbook nobody has verified in three
months is a liability, because the commands in it silently stop working.
-->

## Symptom

`capacity_utilisation` sits at or near 1.0 for one or more tenants while
`operations_in_flight` for those tenants is at or near zero. Typically surfaces
as the `CapacitySaturated` alert firing with no matching traffic, or as tenants
reporting that requests are rejected with 409 when they are not doing anything.

## Confirm

Confirm the discrepancy is real before acting. The two metrics are sampled
independently and a single scrape can disagree.

```bash
# Live reservations vs the account's stored `held`, per tenant.
psql "$DATABASE_URL" -c "
  SELECT a.tenant_id,
         a.held,
         COALESCE(SUM(r.amount) FILTER (WHERE r.expires_at > now()), 0) AS live,
         COUNT(*) FILTER (WHERE r.expires_at <= now())                  AS expired_rows
  FROM capacity_accounts a
  LEFT JOIN reservations r ON r.tenant_id = a.tenant_id
  GROUP BY a.tenant_id, a.held
  HAVING a.held <> COALESCE(SUM(r.amount) FILTER (WHERE r.expires_at > now()), 0)
  ORDER BY a.held - COALESCE(SUM(r.amount) FILTER (WHERE r.expires_at > now()), 0) DESC
  LIMIT 20;"
```

If `held` matches `live`, this is not the problem — the tenant genuinely is at
its ceiling, and the question is why their operations are not completing. Stop
here and investigate the flow instead.

If `held` exceeds `live`, [INV-CAP-03](/domain/capacity/tenant-capacity.md) has been
violated and you are in the right runbook.

## Procedure

1. Record the current divergence, so you can prove the fix worked:

   ```bash
   psql "$DATABASE_URL" -At -c "
     SELECT tenant_id, held FROM capacity_accounts
     WHERE tenant_id IN ($TENANTS);" > /tmp/held-before.txt
   ```

2. Identify whether expired rows are simply unread. Lazy expiry means nothing
   releases capacity until a read touches the row, so a tenant that stopped
   sending traffic keeps its `held` value:

   ```bash
   psql "$DATABASE_URL" -c "
     SELECT tenant_id, count(*), min(expires_at), max(expires_at)
     FROM reservations WHERE expires_at <= now()
     GROUP BY tenant_id ORDER BY count(*) DESC LIMIT 20;"
   ```

3. If the rows are merely unread, force a read rather than deleting anything.
   This takes the same path as production traffic and emits the release events
   downstream consumers expect:

   ```bash
   ./bin/capacity reconcile --tenant "$TENANT_ID" --dry-run
   ./bin/capacity reconcile --tenant "$TENANT_ID"
   ```

4. Re-run the confirmation query. `held` should now equal `live`.

5. If `held` still exceeds `live` after reconciliation, the divergence is not
   expiry — it is a lost release, and the reconciler will have logged which
   reservation ids it could not account for:

   ```bash
   kubectl logs -l app=capacity --since=15m | grep -F 'reconcile.unaccounted'
   ```

6. Capture those ids and escalate. Do not correct `held` by hand.

## Escalate when

Reconciliation does not close the gap, or the same tenant appears in this
runbook twice within seven days. Both mean a release is being lost rather than
deferred, which is a correctness bug in the authorisation flow and not an
operational condition.

Escalate to the owning team with the unaccounted reservation ids from step 5.
If more than 5% of tenants are affected, page rather than filing.

## Do not

**Do not `UPDATE capacity_accounts SET held = ...` by hand.** It makes the
symptom disappear and destroys the evidence needed to find the lost release.
The next occurrence then looks like the first one, and the underlying bug
survives indefinitely.

**Do not delete expired reservation rows directly.** Deleting them bypasses the
release path, so `held` is never decremented and the divergence gets worse
rather than better. Deletion is what the reconciler does *after* accounting for
the row.

**Do not raise the tenant's ceiling to unblock them.** The ceiling is
entitlement, owned by another system; changing it here diverges the two and the
next entitlement sync silently reverts it.
