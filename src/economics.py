"""M2 unit economics + OR layer (break-even, window sizing, store selection, fee policy)."""
import pandas as pd, numpy as np, json, itertools
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
cs = json.load(open("data/raw/cost_sheet.json")); rc = pd.read_csv("data/raw/cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
GM, PACK, SC = cs["gross_margin_on_goods"], cs["packaging_cost_per_order"], cs["night_store_cost_per_store_per_night_inr"]
o = pd.read_csv("data/clean/orders_clean.csv.gz", parse_dates=["order_ts_ist"]); o = o[o.since_launch].copy()
stores = pd.read_csv("data/raw/stores.csv"); NIGHTS = o.order_ts_ist.dt.normalize().nunique()
o["net_rev"] = GM*(o.gmv-o.discount)+o.delivery_fee; o["rider"] = o.hour.map(rc); o["pack"] = PACK
o["m0"] = o.net_rev-o.rider-o.pack                                    # margin before night store cost
ns = stores[stores.night_enabled].groupby("city").size(); store_cost_city = ns*NIGHTS*SC
# ---------- M2: margin build-up by hour band x city (night store cost spread over that city's night orders)
def build(g, store_cost):
    n = len(g); return pd.Series(dict(orders=n, gmv_per_order=g.gmv.mean(), discount=g.discount.mean(), net_rev=g.net_rev.mean(), rider=g.rider.mean(),
        packaging=PACK, store=store_cost/n if store_cost else 0.0, cm_per_order=(g.m0.sum()-store_cost)/n))
rows = []
for (band, city), g in o.groupby(["hour_band", "city"], observed=True):
    rows.append(dict(hour_band=band, city=city, **build(g, store_cost_city[city] if band == "Night 00-04" else 0).to_dict()))
for band, g in o.groupby("hour_band", observed=True):
    rows.append(dict(hour_band=band, city="ALL", **build(g, store_cost_city.sum() if band == "Night 00-04" else 0).to_dict()))
bt = pd.DataFrame(rows); bt.to_csv("outputs/margin_by_band_city.csv", index=False); print(bt.round(1).to_string())
# ---------- per-hour night economics (is every night hour worth keeping open?)
sh = stores.night_enabled.sum(); hrs = []
for h, g in o[o.is_night].groupby("hour"):
    hrs.append(dict(hour=h, orders=len(g), orders_per_store_hour=len(g)/(sh*NIGHTS), margin_before_store=g.m0.sum(), store_cost_if_linear=sh*NIGHTS*SC/4, net=g.m0.sum()-sh*NIGHTS*SC/4))
hrs = pd.DataFrame(hrs); hrs.to_csv("outputs/night_hour_economics.csv", index=False); print(hrs.round(1))
# same by experiment arm
arm = []
for h, gg in o[o.is_night].groupby(["hour", "experiment_group"]):
    arm.append(dict(hour=h[0], arm=h[1], orders=len(gg), m0_per_order=gg.m0.mean()))
print(pd.DataFrame(arm).pivot(index="hour", columns="arm", values="m0_per_order").round(1))
# ---------- store-level night P&L + break-even
nn = o[o.is_night & o.night_enabled]
sp = nn.groupby(["city", "store_id"]).agg(night_orders=("order_id", "count"), m0=("m0", "sum")).reset_index()
sp["store_cost"] = NIGHTS*SC; sp["night_pnl"] = sp.m0-sp.store_cost; sp["orders_per_night"] = sp.night_orders/NIGHTS
sp["m0_per_order"] = sp.m0/sp.night_orders; sp["breakeven_orders_per_night"] = SC/sp.m0_per_order
sp = stores[stores.night_enabled][["store_id"]].merge(sp, on="store_id", how="left"); sp.to_csv("outputs/store_night_pnl.csv", index=False); print(sp.round(1).to_string())
tot_m0 = nn.m0.sum(); print("night total m0", tot_m0, "store cost", sh*NIGHTS*SC, "NIGHTS", NIGHTS)
# ---------- break-even volume overall & by fee policy
pol = []
for lab, g in [("as-run (mixed)", nn), ("control: Rs25 night fee", nn[nn.experiment_group == "control"]), ("free delivery", nn[nn.experiment_group == "free_delivery"])]:
    m = g.m0.mean(); pol.append(dict(policy=lab, m0_per_order=m, orders_per_store_night_now=len(g)/(g.store_id.nunique()*NIGHTS)*(2 if "as-run" not in lab else 1),
                                    breakeven_orders_per_store_night=SC/m))
pol = pd.DataFrame(pol); pol.to_csv("outputs/breakeven_by_policy.csv", index=False); print(pol.round(2))
# ---------- OR model 1: store selection with demand recapture rho (enumerate subsets per city; exact optimum)
res = []
for city, sdf in sp.groupby("city"):
    ids = list(sdf.store_id); m0 = dict(zip(sdf.store_id, sdf.m0))
    for rho in [0.0, 0.25, 0.5, 0.75]:
        best = None
        for k in range(0, len(ids)+1):
            for S in itertools.combinations(ids, k):
                lost = sum(m0[i] for i in ids if i not in S)
                gain = (rho*lost if k > 0 else 0)
                val = sum(m0[i] for i in S) + gain - len(S)*NIGHTS*SC
                if best is None or val > best[0]: best = (val, S)
        res.append(dict(city=city, rho=rho, open_stores=len(best[1]), keep=",".join(best[1]), city_night_profit=best[0]))
sel = pd.DataFrame(res); sel.to_csv("outputs/store_selection.csv", index=False); print(sel.round(0).to_string())
# ---------- OR model 2: operating window (contiguous hours from midnight), cost linear in hours open
win = hrs.copy(); win["cum_net"] = win.net.cumsum(); print("window profit by closing hour:", win[["hour", "cum_net"]].round(0).values.tolist())

# ---------- scenarios for the CFO decision (per 56 nights; volume scaled from control arm to all users)
sc = []
scale = 42000/ (pd.read_csv("data/raw/experiment_assignment.csv").experiment_group=="control").sum()
ctrl = nn[nn.experiment_group == "control"]
for city in ns.index:
    cc = ctrl[ctrl.city == city]; cost = ns[city]*NIGHTS*SC
    as_run = nn[nn.city == city]
    sc.append(dict(city=city, as_run=as_run.m0.sum()-cost, paid_fee_all=cc.m0.sum()*scale-cost, night_stores=int(ns[city]),
                   orders_per_store_night_paid=len(cc)*scale/(ns[city]*NIGHTS), breakeven_paid=SC/cc.m0.mean()))
sc = pd.DataFrame(sc); sc.loc[len(sc)] = ["TOTAL", sc.as_run.sum(), sc.paid_fee_all.sum(), sc.night_stores.sum(), np.nan, np.nan]
sc.to_csv("outputs/scenarios.csv", index=False); print(sc.round(1))

# ---------- store selection again under PAID-FEE economics (the recommended policy), exact enumeration per city
sp2 = ctrl.groupby(["city", "store_id"]).m0.sum().mul(scale).rename("m0").reset_index()
res2 = []
for city, sdf in sp2.groupby("city"):
    ids = list(sdf.store_id); m0 = dict(zip(sdf.store_id, sdf.m0))
    for rho in [0.0, 0.25, 0.5, 0.75]:
        best = max(((sum(m0[i] for i in S) + (rho*sum(m0[i] for i in ids if i not in S) if S else 0) - len(S)*NIGHTS*SC, S)
                    for k in range(len(ids)+1) for S in itertools.combinations(ids, k)), key=lambda t: t[0])
        res2.append(dict(city=city, recapture_rho=rho, stores_open=len(best[1]), keep=",".join(best[1]), profit_56_nights=round(best[0])))
s2 = pd.DataFrame(res2); s2.to_csv("outputs/store_selection_paid_fee.csv", index=False); print(s2.to_string())
