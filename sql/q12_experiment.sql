-- Q12 night orders per ASSIGNED user since launch (all assigned users in denominator, including zero-order users)
WITH n AS (SELECT customer_id, COUNT(*) AS night_orders FROM orders WHERE since_launch AND is_night GROUP BY customer_id),
u AS (SELECT a.experiment_group, a.customer_id, COALESCE(n.night_orders,0) AS k FROM assign a LEFT JOIN n USING (customer_id)),
g AS (SELECT experiment_group, COUNT(*) AS users, SUM(k) AS night_orders, SUM(k)*1.0/COUNT(*) AS per_user FROM u GROUP BY 1)
SELECT f.users AS free_users, c.users AS control_users, f.night_orders AS free_orders, c.night_orders AS control_orders,
       ROUND(f.per_user,4) AS free_per_user, ROUND(c.per_user,4) AS control_per_user,
       ROUND(100.0*(f.per_user/c.per_user-1),2) AS lift_pct
FROM g f, g c WHERE f.experiment_group='free_delivery' AND c.experiment_group='control';
