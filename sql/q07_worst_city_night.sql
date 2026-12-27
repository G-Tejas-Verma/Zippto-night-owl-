-- Q7 contribution margin per NIGHT order by city (most negative first)
WITH a AS (SELECT city, COUNT(*) AS night_orders, SUM(margin_before_store) AS m FROM econ WHERE since_launch AND is_night GROUP BY city)
SELECT a.city, a.night_orders, c.n_night_stores, ROUND(c.total_night_store_cost,0) AS night_store_cost,
       ROUND((a.m - c.total_night_store_cost)/a.night_orders,2) AS night_cm_per_order
FROM a JOIN night_store_cost c USING (city) ORDER BY night_cm_per_order;
