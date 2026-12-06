-- Full reconciliation of System A (trading) vs System B (ledger).
-- :tol is the business-approved absolute amount tolerance (bound from Python, default 1.00).
WITH keys AS (                          -- the universe: every txn_id in A or B
    SELECT txn_id FROM a
    UNION                               -- UNION removes duplicates -> one row per ID
    SELECT txn_id FROM b
)
SELECT k.txn_id,
       a.account    AS a_account,   b.account    AS b_account,
       COALESCE(a.currency, b.currency) AS currency,
       a.trade_date AS a_date,      b.trade_date AS b_date,
       a.amount     AS a_amount,    b.amount     AS b_amount,
       ROUND(COALESCE(a.amount, 0) - COALESCE(b.amount, 0), 2) AS diff,   -- missing side counts as 0
       CASE                                                              -- primary root cause, in order
           WHEN a.txn_id IS NULL                  THEN 'MISSING_IN_A'
           WHEN b.txn_id IS NULL                  THEN 'MISSING_IN_B'
           WHEN a.account    <> b.account         THEN 'MAPPING'
           WHEN a.trade_date <> b.trade_date      THEN 'TIMING'
           WHEN ABS(a.amount - b.amount) > :tol + 1e-9 THEN 'AMOUNT'
           WHEN a.amount <> b.amount              THEN 'MATCHED_WITHIN_TOL'
           ELSE 'MATCHED'
       END AS status,
       -- independent flags so co-occurring problems are not hidden by the primary status
       (a.txn_id IS NOT NULL AND b.txn_id IS NOT NULL AND a.account <> b.account)          AS flag_mapping,
       (a.txn_id IS NOT NULL AND b.txn_id IS NOT NULL AND a.trade_date <> b.trade_date)    AS flag_timing,
       (a.txn_id IS NOT NULL AND b.txn_id IS NOT NULL AND ABS(a.amount - b.amount) > :tol + 1e-9) AS flag_amount
FROM keys k
LEFT JOIN a ON a.txn_id = k.txn_id      -- two LEFT JOINs onto the key universe =
LEFT JOIN b ON b.txn_id = k.txn_id;     -- a portable FULL OUTER JOIN
