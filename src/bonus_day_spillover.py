"""Bonus 1 - do night users order more during the day too?
Naive comparison is biased (night users are heavier users), so we use three views:
 (a) descriptive, (b) difference-in-differences vs pre-launch, matched on pre-launch day orders, (c) the randomised check (free delivery arm)."""
import pandas as pd, numpy as np
from scipy import stats
o = pd.read_csv("data/clean/orders_clean.csv.gz", parse_dates=["order_ts_ist"])
a = pd.read_csv("data/raw/experiment_assignment.csv"); users = a[["customer_id", "experiment_group"]].copy()
PRE_W, POST_W = 8, 8   # weeks 1-8 pre, 9-16 post
day = o[~o.is_night]
users["pre_day"] = users.customer_id.map(day[~day.since_launch].groupby("customer_id").size()).fillna(0)
users["post_day"] = users.customer_id.map(day[day.since_launch].groupby("customer_id").size()).fillna(0)
nt = o[o.is_night & o.since_launch].groupby("customer_id").size()
users["night_orders"] = users.customer_id.map(nt).fillna(0); users["night_user"] = users.night_orders > 0
users["pre_day_bin"] = pd.cut(users.pre_day, [-1, 0, 1, 2, 3, 4, 5, 6, 8, 100])
rows = []
# (a) descriptive
d = users.groupby("night_user").agg(users=("customer_id", "count"), pre_day=("pre_day", "mean"), post_day=("post_day", "mean")).reset_index()
d["change"] = d.post_day-d.pre_day; d["change_pct"] = 100*d.change/d.pre_day; print(d.round(3)); d.to_csv("outputs/bonus_day_descriptive.csv", index=False)
# (b) DiD within pre-launch-activity strata (matching on pre_day_bin) -> weighted by night-user count
res = []
for b, g in users.groupby("pre_day_bin", observed=True):
    n1, n0 = g[g.night_user], g[~g.night_user]
    if len(n1) < 30 or len(n0) < 30: continue
    did = (n1.post_day-n1.pre_day).mean()-(n0.post_day-n0.pre_day).mean()
    se = np.sqrt((n1.post_day-n1.pre_day).var()/len(n1)+(n0.post_day-n0.pre_day).var()/len(n0))
    res.append(dict(stratum=str(b), night_users=len(n1), others=len(n0), did=did, se=se, pre_mean_night=n1.pre_day.mean(), pre_mean_other=n0.pre_day.mean()))
r = pd.DataFrame(res); w = r.night_users/r.night_users.sum()
did = (r.did*w).sum(); se = np.sqrt(((r.se*w)**2).sum()); print(r.round(3)); print("matched DiD (day orders per user, 8wk):", round(did, 3), "CI", round(did-1.96*se, 3), round(did+1.96*se, 3))
r.to_csv("outputs/bonus_day_did_strata.csv", index=False)
# (c) randomised: free vs control, day orders
f, c = users[users.experiment_group == "free_delivery"], users[users.experiment_group == "control"]
diff = f.post_day.mean()-c.post_day.mean(); se = np.sqrt(f.post_day.var()/len(f)+c.post_day.var()/len(c))
print("RCT day orders/user free", round(f.post_day.mean(), 3), "ctrl", round(c.post_day.mean(), 3), "diff", round(diff, 3), "CI", round(diff-1.96*se, 3), round(diff+1.96*se, 3), "p", stats.ttest_ind(f.post_day, c.post_day, equal_var=False).pvalue)
# among users with any night order, does free delivery change day orders? (post-treatment subgroup: descriptive only)
fn, cn = f[f.night_user], c[c.night_user]; print("night users only: free", round(fn.post_day.mean(), 3), "ctrl", round(cn.post_day.mean(), 3), "n", len(fn), len(cn))
# (d) pre-launch share of day orders vs night intensity: dose-response
users["night_dose"] = pd.cut(users.night_orders, [-1, 0, 2, 5, 100], labels=["0", "1-2", "3-5", "6+"])
dd = users.groupby("night_dose", observed=True).agg(users=("customer_id", "count"), pre_day=("pre_day", "mean"), post_day=("post_day", "mean")).reset_index()
dd["change"] = dd.post_day-dd.pre_day; print(dd.round(3)); dd.to_csv("outputs/bonus_day_dose.csv", index=False)
