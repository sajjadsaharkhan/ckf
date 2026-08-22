# Rule — exemplar

The frontmatter below is part of the lesson: it shows the exact field
usage this type requires. In the real bundle this file lives at its
canonical path and the block is true YAML frontmatter.

```yaml
type: Rule
id: RULE-persistence
title: Persistence conventions
description: Money precision, ledger immutability, and migration discipline for EF Core against MySQL 8.
status: active
authored_by: human
tags: [platform, data-model]
timestamp: 2026-07-22T00:00:00Z
paths:
  - src/**/Persistence/**
  - src/**/*Configuration.cs
  - src/**/Migrations/**
code: [src/Shared/Persistence/]
derived_from: [ADR-0004]
```

## Rules

- Money columns MUST be declared `decimal(18,0)` with an explicit
  `HasPrecision(18, 0)`. MySQL's bare `decimal` silently becomes
  `decimal(10,0)` and truncates.
- Money MUST be stored as an integer minor unit. Never a floating type,
  never a scaled decimal.
- Ledger tables MUST NOT have an UPDATE or DELETE path. Corrections are new
  entries with the opposite `direction`.
- Sign MUST be carried by the `direction` column, not by a negative amount.
  Reconciliation queries index on `direction`. (See ADR-0004.)
- Every migration MUST be reversible or MUST state in its class summary why it
  is not.
- Reads that will be followed by a write within the same transaction MUST use
  an explicit row lock. Do not rely on the default isolation level.
- Entity configurations SHOULD live beside their entity, not in a shared
  configuration assembly.

## Examples

### Money precision

Wrong:

```csharp
builder.Property(x => x.CeilingAmount)
       .HasColumnType("decimal");        // becomes decimal(10,0) in MySQL 8
```

Right:

```csharp
builder.Property(x => x.CeilingAmount)
       .HasPrecision(18, 0)
       .IsRequired();
```

### Ledger corrections

Wrong:

```csharp
var entry = await _db.CreditLedger.FirstAsync(e => e.Id == id);
entry.Amount = correctedAmount;          // mutates an append-only table
await _db.SaveChangesAsync();
```

Right:

```csharp
_db.CreditLedger.Add(new CreditLedgerEntry {
    OrganizationId = entry.OrganizationId,
    Amount         = entry.Amount,
    Direction      = entry.Direction.Inverse(),   // reverse the original
    Reason         = LedgerReason.Correction,
    CorrectsEntryId = entry.Id
});
_db.CreditLedger.Add(new CreditLedgerEntry { /* the corrected entry */ });
await _db.SaveChangesAsync();
```
