-- Q2 net GMV (GMV - refunds) by city since launch, ranked. Refund tied to ORIGINAL order.
SELECT RANK() OVER (ORDER BY SUM(gmv - refund_amt) DESC) AS rank, city,
       ROUND(SUM(gmv),0) AS gmv, ROUND(SUM(refund_amt),0) AS refunds, ROUND(SUM(gmv - refund_amt),0) AS net_gmv
FROM orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
