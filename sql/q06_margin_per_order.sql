-- Q6 contribution margin per order. Night = (sum of order margins - TOTAL night store cost incl. empty store-nights) / night orders
WITH n AS (SELECT SUM(total_night_store_cost) AS store_cost FROM night_store_cost),
a AS (SELECT daypart, COUNT(*) AS orders, SUM(net_revenue) AS rev, SUM(rider_cost) AS rider, SUM(packaging) AS pack,
             SUM(margin_before_store) AS m FROM econ WHERE since_launch GROUP BY daypart)
SELECT daypart, orders, ROUND(rev/orders,2) AS net_rev_per_order, ROUND(rider/orders,2) AS rider_per_order,
       ROUND(pack/orders,2) AS pack_per_order,
       ROUND(CASE WHEN daypart='night' THEN store_cost/orders ELSE 0 END,2) AS store_per_order,
       ROUND((m - CASE WHEN daypart='night' THEN store_cost ELSE 0 END)/orders,2) AS contribution_margin_per_order
FROM a, n ORDER BY daypart DESC;
