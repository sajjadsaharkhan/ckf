# Runbook — exemplar

The frontmatter below is part of the lesson: it shows the exact field
usage this type requires. In the real bundle this file lives at its
canonical path and the block is true YAML frontmatter.

```yaml
type: Runbook
id: RUN-cycle-close-stuck
title: Cycle close stuck
description: A billing cycle has passed its boundary and has not produced invoices.
status: active
authored_by: human
tags: [billing, lifecycle]
timestamp: 2026-08-09T00:00:00Z
owner: sajjad
related: [/flows/close-cycle-and-invoice.md]
```

## Symptom

Alert `CycleCloseOverdue`, or an organisation reports a missing invoice. The
cycle row shows `Status = Closing` more than 30 minutes after its boundary.

## Confirm

Verify it is genuinely stuck rather than slow. A large organisation can take
several minutes legitimately.

```sql
SELECT id, organization_id, status, boundary_at,
       TIMESTAMPDIFF(MINUTE, boundary_at, NOW()) AS minutes_overdue
FROM billing_cycles
WHERE status = 'Closing'
  AND boundary_at < NOW() - INTERVAL 30 MINUTE
ORDER BY minutes_overdue DESC;
```

Then confirm CronService is alive and check whether it is working or wedged:

```bash
kubectl logs -n b2bcredit deploy/cronservice --since=30m | grep -i "cycle-close"
```

If you see progress log lines advancing, it is slow, not stuck. Wait.

## Procedure

1. Identify the stuck cycle IDs from the query above.

2. Check for a held lock:

   ```sql
   SELECT * FROM performance_schema.data_locks
   WHERE object_name = 'organization_credit_accounts';
   ```

3. If a lock is held by a dead session, note the session ID and restart
   CronService. Do not kill the MySQL session directly — the pod restart
   releases it cleanly and avoids a partially rolled back close.

   ```bash
   kubectl rollout restart -n b2bcredit deploy/cronservice
   ```

4. Cycle close is idempotent per cycle. Re-running is safe and will resume:

   ```bash
   kubectl exec -n b2bcredit deploy/cronservice -- \
     dotnet CronService.dll close-cycle --cycle-id <ID> --resume
   ```

5. Confirm invoices exist:

   ```sql
   SELECT cycle_id, COUNT(*) FROM invoices WHERE cycle_id = <ID> GROUP BY cycle_id;
   ```

## Escalate when

- The cycle has been `Closing` for over 2 hours — page the on-call architect.
- Invoices exist but their totals disagree with the ledger — **stop and escalate
  to Finance before touching anything else.** Do not attempt a correction.
- More than five organisations are affected simultaneously; this indicates a
  systemic fault rather than one stuck cycle.

## Do not

- **Do not run `close-cycle` without `--resume`.** Without it, the job starts
  from the beginning and can emit a second invoice for the same cycle. Invoices
  are immutable, so a duplicate requires a manual Finance correction.
- **Do not manually update `billing_cycles.status`.** The close is a state
  machine; forcing the status skips the ledger snapshot and the invoice will be
  built from the wrong position.
- **Do not delete a partially written invoice.** Escalate to Finance instead.
