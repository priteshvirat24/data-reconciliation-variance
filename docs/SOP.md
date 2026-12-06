# SOP: Daily Trade-to-Ledger Reconciliation

| Field | Value |
|---|---|
| Document owner | Reconciliations team lead |
| Approver | Financial Controller |
| Version | 2.0 |
| Frequency | Daily, by 10:00 for the prior business day |

## 1. Purpose and scope
Prove that every trade in the trading system (System A) is recorded in the general ledger (System B) with the same account, date and amount, and that every ledger entry is supported by a trade. Scope: all accounts and currencies in the extracts.

## 2. Inputs
| Input | Source | Expected |
|---|---|---|
| `system_a_trades.csv` | Trading system end-of-day extract | By 07:00 |
| `system_b_ledger.csv` | General ledger extract | By 07:00 |

Record the extract timestamp and row counts. Never edit an input file; corrections happen in the source system.

## 3. Pre-checks (blocking)
The run stops automatically if any of these fail (`input_controls.csv`):
1. Required columns present
2. No null and no duplicate `txn_id`
3. Amounts numeric and populated; dates valid ISO dates

If a check fails: do not reconcile. Notify the data owner, log the incident and re-run on the corrected extract.

## 4. Run
```bash
python -m reconciliation --tolerance 1.00
```
The tolerance ($1.00 absolute, for rounding) is approved by the Financial Controller. Any change needs written approval and a version change of this SOP.

## 5. Tie-out (blocking)
The pipeline confirms that every A and B record appears exactly once and that the sum of individual differences equals A total − B total. A failure means the reconciliation itself is wrong: stop and escalate to the team lead.

## 6. Break investigation
| Break | Owner | Target resolution |
|---|---|---|
| TIMING | Ops – Trade Support | T+1 (should self-clear) |
| MAPPING | Reference Data | T+2; fix the mapping table, not just the entry |
| MISSING_IN_B | Ops – Settlements | T+1 |
| MISSING_IN_A | Finance – GL team | T+2; support or reverse the journal |
| AMOUNT | Product Control | T+2 |

The **maker** investigates, records the action taken and attaches an **evidence reference** (journal ID, ticket, confirmation).

## 7. Maker-checker
- A different, authorised **checker** reviews the evidence and approves or rejects. The tool refuses a closure without evidence or where maker = checker.
- The checker re-performs at least the five largest breaks by absolute value.
- Rejected items return to OPEN with the checker's reason.

## 8. Escalation
| Condition | Escalate to |
|---|---|
| Any single break > $10,000 | Team lead, same day |
| Break open > 3 business days | Team lead |
| Break open > 5 business days, or total open > $100,000 | Financial Controller and management report |
| Pressure to clear a break without evidence | Team lead's manager / Compliance |

Never "plug" a difference or park it in a suspense account to make the reconciliation balance.

## 9. Sign-off and retention
The checker signs off the daily reconciliation once all breaks are either closed with evidence or open with an owner and target date. Inputs, outputs, the register and the audit trail are retained for the firm's record-retention period. Re-running with the same inputs must reproduce the same results.
