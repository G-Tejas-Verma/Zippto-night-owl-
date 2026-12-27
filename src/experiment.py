"""M4 - experiment readout. Unit of analysis = ASSIGNED USER (42,000), zero-order users included."""
import pandas as pd, numpy as np, json
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.proportion import proportions_ztest, confint_proportions_2indep
o = pd.read_csv("data/clean/orders_clean.csv.gz", parse_dates=["order_ts_ist"])
a = pd.read_csv("data/raw/experiment_assignment.csv"); c = pd.read_csv("data/raw/customers.csv")
cs = json.load(open("data/raw/cost_sheet.json")); rc = pd.read_csv("data/raw/cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
o["net_rev"] = cs["gross_margin_on_goods"]*(o.gmv-o.discount)+o.delivery_fee
o["margin"] = o.net_rev - o.hour.map(rc) - cs["packaging_cost_per_order"]
n = o[o.since_launch & o.is_night]
res = {}
# ---- 1. randomisation checks
d = a.merge(c, on="customer_id"); d["g"] = (d.experiment_group=="free_delivery").astype(int)
nf, nc = d.g.sum(), (1-d.g).sum()
chi_srm = stats.chisquare([nf, nc]); res["SRM_p"] = chi_srm.pvalue; res["n_free"], res["n_ctrl"] = int(nf), int(nc)
res["city_balance_p"] = stats.chi2_contingency(pd.crosstab(d.city, d.g))[1]
d["tenure"] = (pd.Timestamp("2026-09-28")-pd.to_datetime(d.signup_date)).dt.days
res["tenure_ttest_p"] = stats.ttest_ind(d[d.g==1].tenure, d[d.g==0].tenure, equal_var=False).pvalue
pre = o[~o.since_launch].groupby("customer_id").size().rename("pre_orders")      # pre-period activity = covariate balance
pre_n = o[~o.since_launch & o.is_night].groupby("customer_id").size().rename("pre_night")
d = d.merge(pre, on="customer_id", how="left").merge(pre_n, on="customer_id", how="left").fillna({"pre_orders":0,"pre_night":0})
res["pre_orders_mean_free"], res["pre_orders_mean_ctrl"] = d[d.g==1].pre_orders.mean(), d[d.g==0].pre_orders.mean()
res["pre_orders_p"] = stats.ttest_ind(d[d.g==1].pre_orders, d[d.g==0].pre_orders, equal_var=False).pvalue
# ---- 2. user-level outcomes
u = d[["customer_id","g","city"]].merge(n.groupby("customer_id").agg(k=("order_id","count"), gmv=("gmv","sum"), margin=("margin","sum")).reset_index(), on="customer_id", how="left").fillna({"k":0,"gmv":0,"margin":0})
u["conv"] = (u.k>0).astype(int)
def lift(x1, x0): return x1.mean()/x0.mean()-1
def boot_ci(col, B=2000, seed=1):
    rng = np.random.default_rng(seed); f, c0 = u[u.g==1][col].values, u[u.g==0][col].values
    r = [rng.choice(f, f.size).mean()/rng.choice(c0, c0.size).mean()-1 for _ in range(B)]
    return np.percentile(r,[2.5,97.5])
rows = []
for col, lab in [("conv","Conversion (>=1 night order per assigned user)"),("k","Night orders per assigned user (frequency)")]:
    f, c0 = u[u.g==1][col], u[u.g==0][col]
    t = stats.ttest_ind(f, c0, equal_var=False); diff = f.mean()-c0.mean(); se = np.sqrt(f.var()/len(f)+c0.var()/len(c0))
    lo, hi = boot_ci(col)
    rows.append(dict(metric=lab, free=f.mean(), control=c0.mean(), diff=diff, diff_ci_lo=diff-1.96*se, diff_ci_hi=diff+1.96*se, lift_pct=100*lift(f,c0), lift_ci_lo=100*lo, lift_ci_hi=100*hi, p_value=t.pvalue))
# per assigned user margin & GMV (the economic bottom line: includes the fee we waived)
for col, lab in [("gmv","Night GMV per assigned user (Rs)"),("margin","Night margin per assigned user, before store cost (Rs)")]:
    f, c0 = u[u.g==1][col], u[u.g==0][col]; t = stats.ttest_ind(f, c0, equal_var=False); diff=f.mean()-c0.mean(); se=np.sqrt(f.var()/len(f)+c0.var()/len(c0))
    lo, hi = boot_ci(col)
    rows.append(dict(metric=lab, free=f.mean(), control=c0.mean(), diff=diff, diff_ci_lo=diff-1.96*se, diff_ci_hi=diff+1.96*se, lift_pct=100*lift(f,c0), lift_ci_lo=100*lo, lift_ci_hi=100*hi, p_value=t.pvalue))
# AOV and margin per ORDER are conditional on ordering (post-treatment) -> descriptive only
for col, lab in [("gmv","AOV (night orders, Rs)"),("margin","Margin per night order before store cost (Rs)")]:
    f, c0 = n[n.experiment_group=="free_delivery"][col if col!="gmv" else "gmv"], n[n.experiment_group=="control"][col if col!="gmv" else "gmv"]
    t = stats.ttest_ind(f, c0, equal_var=False); diff=f.mean()-c0.mean(); se=np.sqrt(f.var()/len(f)+c0.var()/len(c0))
    rows.append(dict(metric=lab+" [conditional]", free=f.mean(), control=c0.mean(), diff=diff, diff_ci_lo=diff-1.96*se, diff_ci_hi=diff+1.96*se, lift_pct=100*lift(f,c0), lift_ci_lo=np.nan, lift_ci_hi=np.nan, p_value=t.pvalue))
tab = pd.DataFrame(rows); tab.to_csv("outputs/experiment_readout.csv", index=False)
# ---- 3. regression-adjusted (CUPED-style: control for pre-period orders & city) for variance reduction
X = pd.get_dummies(d[["g","pre_orders","city"]].merge(u[["customer_id"]], left_index=True, right_index=True) if False else d[["g","pre_orders","city"]], columns=["city"], drop_first=True).astype(float)
m = sm.OLS(u.set_index("customer_id").loc[d.customer_id].k.values, sm.add_constant(X)).fit(cov_type="HC1")
res["adj_effect_orders_per_user"], res["adj_effect_ci"] = float(m.params["g"]), [float(x) for x in m.conf_int().loc["g"]]
# ---- 4. novelty: weekly effect (night orders per assigned user per week), weeks 9..16
n["wk"] = n.week
wk = []
for w in sorted(n.wk.unique()):
    s = n[n.wk==w].groupby("customer_id").size()
    uu = d[["customer_id","g"]].copy(); uu["k"] = uu.customer_id.map(s).fillna(0)
    f, c0 = uu[uu.g==1].k, uu[uu.g==0].k; diff=f.mean()-c0.mean(); se=np.sqrt(f.var()/len(f)+c0.var()/len(c0))
    wk.append(dict(week=int(w), free=f.mean(), control=c0.mean(), lift_pct=100*(f.mean()/c0.mean()-1), diff=diff, ci_lo=diff-1.96*se, ci_hi=diff+1.96*se, p=stats.ttest_ind(f,c0,equal_var=False).pvalue))
wk = pd.DataFrame(wk); wk.to_csv("outputs/experiment_weekly.csv", index=False)
sl = stats.linregress(wk.week, wk.lift_pct); res["weekly_lift_slope_pp_per_week"], res["weekly_lift_slope_p"] = sl.slope, sl.pvalue
# ---- 5. segments: city, new vs existing; day spillover (do free-delivery users order more in DAY too?)
seg = []
for city, gdf in u.groupby("city"):
    f, c0 = gdf[gdf.g==1].k, gdf[gdf.g==0].k; seg.append(dict(city=city, free=f.mean(), control=c0.mean(), lift_pct=100*(f.mean()/c0.mean()-1), p=stats.ttest_ind(f,c0,equal_var=False).pvalue))
pd.DataFrame(seg).to_csv("outputs/experiment_by_city.csv", index=False)
dy = o[o.since_launch & ~o.is_night].groupby("customer_id").size()
dd = d[["customer_id","g"]].copy(); dd["k"] = dd.customer_id.map(dy).fillna(0)
f, c0 = dd[dd.g==1].k, dd[dd.g==0].k; res["day_orders_per_user_free"], res["day_orders_per_user_ctrl"] = f.mean(), c0.mean()
res["day_spillover_lift_pct"], res["day_spillover_p"] = 100*(f.mean()/c0.mean()-1), stats.ttest_ind(f,c0,equal_var=False).pvalue
# ---- 6. fee economics: cost of the waiver on night orders in free group
free_n = n[n.experiment_group=="free_delivery"]; res["fee_waived_per_free_night_order"] = float(n[n.experiment_group=="control"].delivery_fee.mean()-free_n.delivery_fee.mean())
res["ate_margin_per_user_with_store_cost_note"] = "store cost is fixed and identical across arms; it drops out of the difference"
json.dump(res, open("outputs/experiment_summary.json","w"), indent=1, default=float)
pd.set_option("display.width",250); pd.set_option("display.max_columns",20)
print(tab.round(4).to_string()); print(wk.round(4).to_string()); print(pd.DataFrame(seg).round(4)); print(json.dumps(res, indent=1, default=float))
