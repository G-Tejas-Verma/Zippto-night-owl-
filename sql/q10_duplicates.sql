-- Q10 duplicates removed (from the cleaning log, step 'Duplicate order rows'); refund-row duplicates shown separately
SELECT rows_affected AS duplicate_order_rows_removed FROM read_csv_auto('outputs/dq_log.csv') WHERE issue LIKE 'Duplicate order rows%';
