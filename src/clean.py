"""Step 1 - data cleaning. Reads data/raw, writes data/clean + outputs/dq_log.csv.
Every step records rows before/after so M1 can be evidenced."""
import pandas as pd, numpy as np, json
RAW, CLEAN = "data/raw", "data/clean"
LAUNCH = pd.Timestamp("2026-09-28 00:00:00")  # IST
log = []
def step(issue, affected, before, after, fix):
    log.append(dict(issue=issue, rows_affected=int(affected), rows_before=int(before), rows_after=int(after), fix=fix))

o = pd.read_csv(f"{RAW}/orders.csv")
n0 = len(o)

# 1. Timestamps: app = IST, legacy_pos = UTC (trailing Z) -> convert to IST
ts = pd.to_datetime(o.created_at.str.replace("Z", "", regex=False).str.replace("T", " ", regex=False))
is_utc = o.created_at.str.endswith("Z")
assert (is_utc == (o.source_system == "legacy_pos")).all()
o["order_ts_ist"] = ts + pd.to_timedelta(np.where(is_utc, 330, 0), unit="m")
night_wrong = ((ts.dt.hour < 4) != (o.order_ts_ist.dt.hour < 4))[is_utc].sum()
step("Mixed timezones (legacy_pos stamped UTC with 'Z', app stamped IST)", is_utc.sum(), n0, n0,
     f"Added 5h30m to UTC rows. {night_wrong:,} UTC rows would have flipped night/day if left unconverted")

# 2. City spellings
cmap = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai", "gurugram": "Gurugram", "gurgaon": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad"}
canon = o.city.str.strip().str.lower().map(cmap)
assert canon.notna().all()
changed = (canon != o.city).sum()
o["city_raw"], o["city"] = o.city, canon
step("City spelling variants (9 spellings -> 4 cities)", changed, n0, n0, "Mapped via lowercase dictionary (Bombay->Mumbai, BLR/Bangalore->Bengaluru, Gurgaon->Gurugram, Hyd->Hyderabad)")

# 3. Refunds: separate negative rows, id suffix -R
o["is_refund_row"] = o.order_id.str.endswith("-R")
o["base_order_id"] = o.order_id.str.replace("-R$", "", regex=True)

# 4. Duplicates (same order_id logged by both systems or twice). After tz fix, timestamps match exactly.
orders, refunds = o[~o.is_refund_row], o[o.is_refund_row]
dup_o, dup_r = orders.order_id.duplicated().sum(), refunds.order_id.duplicated().sum()
g = orders[orders.order_id.duplicated(keep=False)].groupby("order_id")
conflict = {c: int((g[c].nunique(dropna=False) > 1).sum()) for c in
            ["customer_id", "store_id", "rider_id", "status", "gmv", "discount", "delivery_fee", "delivered_minutes", "order_ts_ist"]}
assert sum(conflict.values()) == 0, conflict   # duplicates identical once tz+city fixed
exact_raw = o.drop(columns=["order_ts_ist", "city_raw", "is_refund_row", "base_order_id"]).duplicated().sum()
step("Duplicate order rows (same order_id: logged by app AND legacy_pos, or exact copies)", dup_o, len(orders), len(orders) - dup_o,
     f"Kept 1 row per order_id; all fields identical after tz/city fix. Raw byte-identical rows: {exact_raw:,}")
orders = orders.drop_duplicates("order_id")
step("Duplicate refund rows (same -R id)", dup_r, len(refunds), len(refunds) - dup_r, "Kept 1 row per refund id")
refunds = refunds.drop_duplicates("order_id")

# 5. Test orders
test = orders.is_test | orders.customer_id.str.startswith("C_TEST")
step("Test orders (is_test=True, customer C_TEST_QA, GMV Rs1)", test.sum(), len(orders), len(orders) - test.sum(), "Dropped")
orders = orders[~test]

# 6. Cancelled
canc = orders.status != "DELIVERED"
step("Cancelled orders (status CANCELLED)", canc.sum(), len(orders), len(orders) - canc.sum(), "Dropped - analysis is on delivered orders")
orders = orders[~canc].copy()

# 7. Refund linkage (original order time, not refund time: refunds are stamped +6h)
refunds = refunds.assign(refund_amt=-refunds.gmv)
orphan = (~refunds.base_order_id.isin(orders.order_id)).sum()
step("Refund rows as negative GMV rows linked by order_id-R", len(refunds), len(refunds), len(refunds) - orphan,
     f"Collapsed to refund_amt per base order; {orphan} orphans dropped. Refund stamped +6h, so night/day is taken from ORIGINAL order")
orders = orders.merge(refunds[["base_order_id", "refund_amt"]].rename(columns={"base_order_id": "order_id"}), on="order_id", how="left")
orders["refund_amt"] = orders.refund_amt.fillna(0.0)

# derived
orders["hour"] = orders.order_ts_ist.dt.hour
orders["is_night"] = orders.hour < 4
orders["since_launch"] = orders.order_ts_ist >= LAUNCH
orders["week"] = ((orders.order_ts_ist.dt.normalize() - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
orders["on_time"] = orders.delivered_minutes <= orders.promised_minutes
orders["hour_band"] = pd.cut(orders.hour, [-1, 3, 5, 11, 17, 21, 23],
                             labels=["Night 00-04", "Early 04-06", "Morning 06-12", "Afternoon 12-18", "Evening 18-22", "Late 22-24"])
stores = pd.read_csv(f"{RAW}/stores.csv")
orders = orders.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
orders = orders.merge(pd.read_csv(f"{RAW}/experiment_assignment.csv")[["customer_id", "experiment_group"]], on="customer_id", how="left")
orders["experiment_group"] = orders.experiment_group.fillna("unassigned")

keep = ["order_id","customer_id","store_id","rider_id","city","order_ts_ist","source_system","gmv","discount","delivery_fee","promo_code",
        "promised_minutes","delivered_minutes","on_time","refund_amt","hour","hour_band","is_night","since_launch","week","night_enabled","experiment_group"]
orders[keep].to_csv(f"{CLEAN}/orders_clean.csv.gz", index=False)
pd.DataFrame(log).to_csv("outputs/dq_log.csv", index=False)
print(pd.DataFrame(log).to_string()); print("clean rows", len(orders), "| max order ts", orders.order_ts_ist.max())
