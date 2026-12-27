-- Q9 refund rate = refunded GMV / GMV, by the original order's day/night
SELECT daypart, ROUND(SUM(refund_amt),0) AS refunded_gmv, ROUND(SUM(gmv),0) AS gmv, ROUND(100.0*SUM(refund_amt)/SUM(gmv),2) AS refund_rate_pct
FROM econ WHERE since_launch GROUP BY daypart ORDER BY daypart DESC;
