# Data Reconciliation & Variance Analysis Automation

![tests](https://github.com/priteshvirat24/data-reconciliation-variance/actions/workflows/ci.yml/badge.svg)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![sql](https://img.shields.io/badge/SQL-SQLite-lightgrey)
![excel](https://img.shields.io/badge/output-Excel-217346)

Automated **trade-to-ledger reconciliation** of **50,000 transactions** between two source systems. It validates both files, matches every record in **SQL** with a business-approved **tolerance**, classifies each break by **root cause** (timing, mapping, missing records, amount), proves the reconciliation itself didn't lose a record, and produces an exception report, **variance commentary**, an Excel review workbook and a **maker-checker resolution register** with an audit trail.

> Synthetic data with deliberately injected breaks, so every result can be checked against a known answer. Real trade data is confidential.

![Breaks and variance bridge](docs/images/breaks_and_bridge.png)

---

## The business problem

The same trade lives in more than one system: the **trading system** where it's booked and the **general ledger** where it's accounted for. If they disagree, the books are wrong. Checking this with VLOOKUPs in Excel is slow, easy to break (formulas overwritten, the reverse lookup forgotten), inconsistent from day to day and leaves no audit trail.

## Results

| | |
|---|---|
| Records compared | System A (trading) **50,000** · System B (ledger) **49,985** · **50,025** distinct IDs |
| Matched | **49,725 (99.4%)**, including 300 rounding differences within the $1.00 tolerance (gross $4.55) |
| Breaks | **300**: 120 timing · 80 mapping · 40 missing in ledger · 35 amount · 25 missing in trading |
| Difference explained | A − B = **$118,201.88**, fully bridged: +$180,997.98 missing in B, −$59,402.35 missing in A, −$3,393.76 amount (gross $12,531.66) |
| Run time | ~1–2 seconds for the full 50,000-row reconciliation |
| Reviewer workload | 300 exceptions to investigate instead of 50,000 rows |

From [`outputs/commentary.md`](outputs/commentary.md):

> **+180,997.98 net: 40 trades not posted to the ledger.** Owner: Ops – Settlements; largest item T115541 (+32,040.82).
> **120 timing breaks, $0 net**: booked on a different day/period. Owner: Ops – Trade Support.

## How it works

```mermaid
flowchart LR
    A[System A<br/>trading] --> V[Input controls<br/>keys, amounts, dates<br/>+ control totals]
    B[System B<br/>ledger] --> V
    V -- fail --> X[STOP]
    V --> M[SQL match<br/>UNION key universe<br/>+ 2 LEFT JOINs]
    M --> C[Classify<br/>missing / mapping /<br/>timing / amount / tolerance]
    C --> T{Tie-out:<br/>every record once,<br/>diffs = total diff}
    T -- fail --> X
    T --> R[Exception report<br/>commentary, charts,<br/>Excel workbook]
    R --> G[Resolution register<br/>maker-checker + audit trail]
```

### The matching SQL ([`sql/reconcile.sql`](sql/reconcile.sql))

```sql
WITH keys AS (SELECT txn_id FROM a UNION SELECT txn_id FROM b)   -- every ID from either side
SELECT k.txn_id, a.amount AS a_amount, b.amount AS b_amount,
       ROUND(COALESCE(a.amount, 0) - COALESCE(b.amount, 0), 2) AS diff,
       CASE WHEN a.txn_id IS NULL                 THEN 'MISSING_IN_A'
            WHEN b.txn_id IS NULL                 THEN 'MISSING_IN_B'
            WHEN a.account    <> b.account        THEN 'MAPPING'
            WHEN a.trade_date <> b.trade_date     THEN 'TIMING'
            WHEN ABS(a.amount - b.amount) > :tol  THEN 'AMOUNT'
            WHEN a.amount <> b.amount             THEN 'MATCHED_WITHIN_TOL'
            ELSE 'MATCHED' END AS status
FROM keys k
LEFT JOIN a ON a.txn_id = k.txn_id
LEFT JOIN b ON b.txn_id = k.txn_id;          -- = a FULL OUTER JOIN that works in any SQL dialect
```

**Why join only on `txn_id`?** Joining on amount or date would turn an amount break into two "missing" records and lose the fact that it's the same trade. Join on the identifier, then compare the attributes. Independent `flag_mapping / flag_timing / flag_amount` columns make sure a trade with two problems doesn't hide the second one behind its primary status.

## Root causes and owners

| Status | Meaning | Example | Owner | Typical fix |
|---|---|---|---|---|
| `TIMING` | Booked on a different day | T100850: 14 Jan in A, 15 Jan in B | Ops – Trade Support | Usually clears T+1; escalate if it ages |
| `MAPPING` | Static/reference data mismatch | T100900: ACC-1001 vs OLD-1001 | Reference Data | Fix the mapping table (root cause), not 80 entries |
| `MISSING_IN_B` | Trade never reached the ledger | T115541, $32,040.82 | Ops – Settlements | Re-send / book in the ledger |
| `MISSING_IN_A` | Ledger entry with no trade | Manual journals / fees | Finance – GL team | Support the journal or reverse it |
| `AMOUNT` | Value differs beyond tolerance | T145875: −$1,752.24 | Product Control | Agree the correct value, amend |
| `MATCHED_WITHIN_TOL` | Rounding ≤ $1.00 | 300 items, $4.55 gross | — | Monitored in aggregate |

## Controls built in

| Control | Type | Where |
|---|---|---|
| Required columns, no null/duplicate keys, numeric amounts, valid dates | Preventive (blocking) | `validation.py` |
| Control totals (row count, amount) captured before matching | Completeness | `validation.control_totals` |
| **Tie-out**: every record appears once; Σ differences = A total − B total | Detective (blocking) | `pipeline.tie_out` |
| Tolerance is a parameter (`--tolerance`), documented and tested at the boundary | Policy | `sql/reconcile.sql`, tests |
| **Maker-checker enforced in code**: evidence required, maker ≠ checker | Segregation of duties | `register.resolve` |
| Append-only audit trail of every resolution decision | Audit trail | `register.resolve` |
| Net **and** gross differences reported (net hides offsetting errors) | Reporting | `matching.summary` |

## Quick start

```bash
git clone https://github.com/priteshvirat24/data-reconciliation-variance.git
cd data-reconciliation-variance
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m reconciliation                    # generates the source files on first run
python -m reconciliation --tolerance 0.01   # try a stricter tolerance
pytest -q                                   # 5 tests
```

## Outputs

| File | Contents |
|---|---|
| `outputs/exception_report.csv` | The 300 breaks with root cause, owner and resolution columns (the register) |
| `outputs/summary.csv` | Count, net and gross difference per status |
| `outputs/control_totals.csv`, `input_controls.csv` | Evidence of the input controls |
| `outputs/commentary.md` | Variance commentary, largest driver first |
| `outputs/reconciliation_review.xlsx` | Checker's workbook: Summary, Control Totals, Input Controls, Exceptions, and a **Checks** sheet of live `COUNTIFS` / `SUMIFS` / `SUMPRODUCT` formulas |
| `outputs/breaks_and_bridge.png` | Break counts and the A → B variance bridge |
| `outputs/recon_full.csv` | All 50,025 rows (generated on run, not committed) |

### Excel review (Power Query + PivotTable)
1. **Data → Get Data → From Text/CSV** → `outputs/recon_full.csv` → **Transform Data**; keep `txn_id`/`account` as Text, dates as Date, amounts as Decimal → **Close & Load** as table `Recon`.
2. **Insert → PivotTable**: `status` in Rows, Count of `txn_id` and Sum of `diff` in Values; add a `currency` slicer.
3. Check the pivot: 120 / 80 / 40 / 35 / 25 breaks, grand total of `diff` = 118,201.88. Tomorrow, **Refresh All** re-runs every step.

## Operating procedure

The full SOP (scope, inputs, controls, investigation, maker-checker, escalation, retention) is in [`docs/SOP.md`](docs/SOP.md).

## Project structure

```
reconciliation/
  __main__.py     CLI (python -m reconciliation)
  data_gen.py     two synthetic systems with injected, known breaks (seed 7)
  validation.py   input controls and control totals
  matching.py     runs the SQL, root causes, owners, summary
  register.py     resolution register, enforced maker-checker, audit trail
  reporting.py    commentary, charts, Excel workbook
  pipeline.py     orchestration and tie-out
sql/reconcile.sql full-outer-join reconciliation with tolerance
docs/SOP.md       standard operating procedure
tests/            pytest suite (run in GitHub Actions)
```

## Limitations and next steps

- One-to-one matching on a shared ID. Next: composite-key and fuzzy passes (date ± 1 day, amount within tolerance) and many-to-one group matching for netted settlements.
- Amounts are USD-equivalent; a production version would also reconcile in original currency and agree the FX rate source.
- Break ageing, auto-escalation of aged items and a persistent (database) register across daily runs.

---

Author: **Pritesh Kumar** · B.Tech, MNIT Jaipur · [LinkedIn](https://linkedin.com/in/pritesh-virat)
