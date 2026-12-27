-- Setup: load clean orders, cost inputs, and build the order-level economics view.
-- Cost inputs come from cost_sheet.json / cost_rider_by_hour.csv (read in run_sql.py as params).
CREATE OR REPLACE TABLE orders AS SELECT * FROM read_csv_auto('data/clean/orders_clean.csv.gz');
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv_auto('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv_auto('data/raw/stores.csv');
CREATE OR REPLACE TABLE assign AS SELECT * FROM read_csv_auto('data/raw/experiment_assignment.csv');

-- order economics: net revenue = 22% of (GMV - discount) + delivery fee ; minus rider (by hour) and packaging
CREATE OR REPLACE VIEW econ AS
SELECT o.*,
       CASE WHEN is_night THEN 'night' ELSE 'day' END AS daypart,
       {gm} * (gmv - discount) + delivery_fee            AS net_revenue,
       r.rider_cost_per_order                            AS rider_cost,
       {pack}                                            AS packaging,
       {gm} * (gmv - discount) + delivery_fee - r.rider_cost_per_order - {pack} AS margin_before_store
FROM orders o JOIN rider_cost r ON o.hour = r.hour;

-- night store cost: every night-enabled store x every night since launch, whether or not it had orders
CREATE OR REPLACE VIEW night_store_cost AS
SELECT s.city, COUNT(*) AS n_night_stores,
       COUNT(*) * (SELECT COUNT(DISTINCT CAST(order_ts_ist AS DATE)) FROM orders WHERE since_launch) * {store_cost} AS total_night_store_cost
FROM stores s WHERE night_enabled GROUP BY s.city;
