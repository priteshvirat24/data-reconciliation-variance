-- Exception counts by root cause
SELECT root_cause, COUNT(*) AS break_count, SUM(ABS(variance)) AS absolute_variance
FROM reconciliation_breaks GROUP BY root_cause ORDER BY absolute_variance DESC;
-- Source completeness and control status
SELECT system_name, expected_count, actual_count, status FROM reconciliation_controls;
