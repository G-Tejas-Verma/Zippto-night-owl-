-- Q3 night share of orders since launch
SELECT ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct,
       SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders, COUNT(*) AS all_orders
FROM orders WHERE since_launch;
