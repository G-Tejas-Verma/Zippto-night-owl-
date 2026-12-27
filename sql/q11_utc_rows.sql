-- Q11 raw rows stamped in UTC (trailing 'Z' = legacy_pos source), counted on the RAW file
SELECT COUNT(*) AS raw_rows_utc FROM read_csv_auto('data/raw/orders.csv', all_varchar=true) WHERE created_at LIKE '%Z';
