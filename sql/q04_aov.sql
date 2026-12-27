-- Q4 AOV (GMV per order) since launch
SELECT daypart, COUNT(*) AS orders, ROUND(AVG(gmv),2) AS aov FROM econ WHERE since_launch GROUP BY daypart ORDER BY daypart DESC;
