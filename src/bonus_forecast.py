"""Bonus 2 - 4-week night demand forecast (28 nights after the data ends: 23 Nov - 20 Dec 2026).
Structure: control-arm demand (trend + day-of-week, quasi-Poisson GLM) x free-delivery lift that decays over weeks.
Scenarios: (A) as run (free delivery for half of users), (B) paid Rs25 fee for everyone, (C) as run with lift fading to zero.
Intervals by simulation (parameter uncertainty + overdispersed daily noise). Backtest: train nights 1-42, predict 43-56."""
import pandas as pd, numpy as np, statsmodels.api as sm, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from scipy.optimize import curve_fit
rng = np.random.default_rng(7)
o = pd.read_csv("data/clean/orders_clean.csv.gz", parse_dates=["order_ts_ist"]); n = o[o.is_night & o.since_launch].copy(); n["date"] = n.order_ts_ist.dt.normalize()
dates = pd.date_range("2026-09-28", "2026-11-22"); fdates = pd.date_range("2026-11-23", periods=28)
users = pd.read_csv("data/raw/experiment_assignment.csv"); SCALE = len(users)/(users.experiment_group == "control").sum()
def daily(g): return g.groupby("date").size().reindex(dates, fill_value=0)
ctrl = daily(n[n.experiment_group == "control"]); free = daily(n[n.experiment_group == "free_delivery"])
def design(ds, t0=dates[0]):
    X = pd.get_dummies(pd.Series(ds.dayofweek, index=ds), prefix="d", drop_first=True).astype(float)
    for c in [f"d_{k}" for k in range(1, 7)]:
        if c not in X: X[c] = 0.0
    X = X[[f"d_{k}" for k in range(1, 7)]]; X.insert(0, "trend", (ds-t0).days.values/28.0); return sm.add_constant(X, has_constant="add")
def fit(y, ds): return sm.GLM(y.values, design(ds), family=sm.families.Poisson()).fit(scale="X2")
def lift_curve(t, c, L, k): return 1+c+L*np.exp(-k*t)            # t = week index since launch (0..)
# ---- backtest: train 42 nights, predict last 14 (total orders per night, all users as run)
def backtest():
    tr, te = dates[:42], dates[42:]; tot = ctrl+free
    m = fit(tot[tr], tr); mu = m.predict(design(te)); naive = np.repeat(tot[tr][-7:].mean(), 14); full_mean = np.repeat(tot[tr].mean(), 14)
    act = tot[te].values; mape = lambda p: np.mean(np.abs(p-act)/act)*100
    return pd.DataFrame(dict(model=["GLM trend+dow (all users)", "naive: last 7 nights mean", "naive: training mean"], MAPE_daily_pct=[mape(mu), mape(naive), mape(full_mean)],
                             bias_total_pct=[100*(mu.sum()/act.sum()-1), 100*(naive.sum()/act.sum()-1), 100*(full_mean.sum()/act.sum()-1)]))
def structured_backtest():
    tr, te = dates[:42], dates[42:]; m = fit(ctrl[tr], tr); mu = m.predict(design(te)).values
    wk_ = np.arange(6); rt = np.array([free[tr][7*w:7*w+7].sum()/ctrl[tr][7*w:7*w+7].sum() for w in wk_])
    po, _ = curve_fit(lift_curve, wk_, rt, p0=[0.0, 0.4, 0.4], bounds=([-0.2, 0, 0.01], [0.5, 2, 5]))
    pred = mu*(1+lift_curve((te-dates[0]).days.values/7.0, *po)); act = (ctrl+free)[te].values
    return dict(model="structured: control GLM x decaying free lift", MAPE_daily_pct=np.mean(np.abs(pred-act)/act)*100, bias_total_pct=100*(pred.sum()/act.sum()-1))
bt = backtest(); bt = pd.concat([bt, pd.DataFrame([structured_backtest()])], ignore_index=True); print(bt.round(2)); bt.to_csv("outputs/forecast_backtest.csv", index=False)
# ---- control demand model (full 56 nights)
m_c = fit(ctrl, dates); Xf = design(fdates); beta = m_c.params.values; cov = m_c.cov_params().values; phi = m_c.scale
print("control trend per 4 weeks: %.3f (p=%.3f)  dispersion phi=%.2f" % (m_c.params["trend"], m_c.pvalues["trend"], phi))
# ---- free-delivery lift decay: weekly ratio free/control, fitted on weeks 9..16
wk = np.arange(8); ratio = np.array([free[(dates >= dates[0]+pd.Timedelta(days=7*w)) & (dates < dates[0]+pd.Timedelta(days=7*(w+1)))].sum() /
                                      ctrl[(dates >= dates[0]+pd.Timedelta(days=7*w)) & (dates < dates[0]+pd.Timedelta(days=7*(w+1)))].sum() for w in wk])
popt, pcov = curve_fit(lambda t, c, L, k: lift_curve(t, c, L, k), wk, ratio, p0=[0.0, 0.4, 0.4], bounds=([-0.2, 0, 0.01], [0.5, 2, 5]))
print("weekly ratio", ratio.round(3), "fit c,L,k", popt.round(3), "asymptotic lift %.1f%%" % (100*popt[0]))
fw = (fdates-dates[0]).days.values/7.0
B = 4000; city_share = n[n.date >= dates[-28]].groupby("city").size(); city_share = city_share/city_share.sum()
sims = {s: np.zeros((B, 28)) for s in ["A_as_run", "B_paid_fee_all", "C_as_run_lift_fades"]}
for b in range(B):
    bb = rng.multivariate_normal(beta, cov); mu = np.exp(Xf.values @ bb)               # control expected orders per night
    ct = rng.negative_binomial(mu/max(phi-1, 0.05), 1/phi) if phi > 1.05 else rng.poisson(mu)  # overdispersed daily noise
    p = rng.multivariate_normal(popt, pcov+1e-9*np.eye(3)); r_fit = np.clip(lift_curve(fw, *p), 0.7, 2.0); r_fade = np.clip(lift_curve(fw, 0.0, p[1], p[2]), 1.0, 2.0)
    sims["A_as_run"][b] = ct*(1+r_fit)                                                   # control half + free half (free = control*ratio)
    sims["B_paid_fee_all"][b] = ct*SCALE                                                # everyone behaves like control (paid fee)
    sims["C_as_run_lift_fades"][b] = ct*(1+r_fade)
rows = []
for s, M in sims.items():
    for j, d in enumerate(fdates):
        for city, sh in city_share.items():
            rows.append(dict(scenario=s, date=d.date(), city=city, forecast=np.mean(M[:, j])*sh, lo80=np.percentile(M[:, j], 10)*sh, hi80=np.percentile(M[:, j], 90)*sh))
fc = pd.DataFrame(rows); fc.to_csv("outputs/forecast_4wk.csv", index=False)
summ = pd.DataFrame([dict(scenario=s, nights=28, p10=np.percentile(M.sum(1), 10), p50=np.percentile(M.sum(1), 50), p90=np.percentile(M.sum(1), 90),
                          per_store_night=np.percentile(M.sum(1), 50)/(16*28)) for s, M in sims.items()])
summ["last_28_actual_nights"] = (ctrl+free)[-28:].sum(); summ.round(0).to_csv("outputs/forecast_summary.csv", index=False); print(summ.round(1).to_string())
# store-level economics of the forecast: expected night margin = orders x margin/order before store cost - 16 stores x 28 nights x 2300
pol = pd.read_csv("outputs/breakeven_by_policy.csv").set_index("policy").m0_per_order      # margin per night order before store cost, from economics.py
M0 = {"A_as_run": pol["as-run (mixed)"], "B_paid_fee_all": pol["control: Rs25 night fee"], "C_as_run_lift_fades": 0.5*pol["control: Rs25 night fee"]+0.5*pol["free delivery"]}
summ["margin_before_store"] = [np.median(sims[s].sum(1))*M0[s] for s in summ.scenario]; summ["store_cost_28n"] = 16*28*2300; summ["night_profit_28n"] = summ.margin_before_store-summ.store_cost_28n
summ.round(0).to_csv("outputs/forecast_summary.csv", index=False); print(summ[["scenario", "margin_before_store", "store_cost_28n", "night_profit_28n"]].round(0).to_string())
# chart
fig, ax = plt.subplots(figsize=(9, 4)); ax.plot(dates, ctrl+free, c="k", label="actual (as run)")
for s, col in [("A_as_run", "tab:blue"), ("B_paid_fee_all", "tab:green"), ("C_as_run_lift_fades", "tab:orange")]:
    M = sims[s]; ax.plot(fdates, M.mean(0), c=col, label=s); ax.fill_between(fdates, np.percentile(M, 10, 0), np.percentile(M, 90, 0), color=col, alpha=.15)
ax.axvline(dates[-1], ls=":", c="grey"); ax.set_ylabel("night orders per night, all cities"); ax.legend(fontsize=7); ax.set_title("4-week night demand forecast (80% intervals)"); fig.tight_layout(); fig.savefig("outputs/forecast_4wk.png", dpi=130)
