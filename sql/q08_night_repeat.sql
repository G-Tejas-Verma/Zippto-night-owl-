-- Q8 night repeat rate: customers with >=1 night order since launch who placed >=2 night orders
WITH c AS (SELECT customer_id, COUNT(*) AS n FROM orders WHERE since_launch AND is_night GROUP BY customer_id)
SELECT COUNT(*) AS night_customers, SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END) AS repeaters,
       ROUND(100.0*SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END)/COUNT(*),2) AS night_repeat_rate_pct FROM c;
