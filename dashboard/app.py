"""Zippto Night Owl dashboard (Streamlit). Run:  streamlit run dashboard/app.py
Filters: city, hour band, week, experiment group. Drill-down: city -> store -> hour."""
import json, pandas as pd, numpy as np, plotly.express as px, streamlit as st
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    o = pd.read_csv(ROOT/"data/clean/orders_clean.csv.gz", parse_dates=["order_ts_ist"])
    cs = json.load(open(ROOT/"data/raw/cost_sheet.json")); rc = pd.read_csv(ROOT/"data/raw/cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
    o["net_rev"] = cs["gross_margin_on_goods"]*(o.gmv-o.discount)+o.delivery_fee
    o["margin_pre_store"] = o.net_rev-o.hour.map(rc)-cs["packaging_cost_per_order"]
    st_ = pd.read_csv(ROOT/"data/raw/stores.csv")
    return o, cs, st_
o, cs, stores = load()
BANDS = ["Night 00-04", "Early 04-06", "Morning 06-12", "Afternoon 12-18", "Evening 18-22", "Late 22-24"]

st.title("Zippto Night Owl: are late-night orders making or losing money?")
f1, f2, f3, f4, f5 = st.columns([1.2, 1.4, 1.4, 1.2, 1])
cities = f1.multiselect("City", sorted(o.city.unique()), default=sorted(o.city.unique()))
bands = f2.multiselect("Hour band", BANDS, default=BANDS)
wk = f3.slider("Week (1 = 3 Aug)", 1, 16, (1, 16))
grp = f4.multiselect("Experiment group", ["control", "free_delivery"], default=["control", "free_delivery"])
since = f5.checkbox("Since launch only (28 Sep+)", value=True)

d = o[o.city.isin(cities) & o.hour_band.isin(bands) & o.week.between(*wk)]
if since: d = d[d.since_launch]
if len(grp) < 2: d = d[d.experiment_group.isin(grp)]          # 'unassigned' (test-adjacent, ~0.1%) shown only when both arms are on
if d.empty: st.warning("No orders for this filter."); st.stop()

# night store cost: all night-enabled stores in the selected cities x nights in the selected window (incl. empty store-nights)
nights = d[d.is_night].order_ts_ist.dt.normalize().nunique() if since else 0
all_nights = o[o.since_launch & o.order_ts_ist.dt.normalize().between(pd.Timestamp("2026-09-28"), pd.Timestamp("2026-11-22"))]
def wk_nights(lo, hi):  # nights since launch inside the selected weeks
    days = pd.date_range("2026-08-03", periods=112)[(lo-1)*7:hi*7]; return int((days >= pd.Timestamp("2026-09-28")).sum())
n_nights = wk_nights(*wk) if "Night 00-04" in bands else 0
n_ns = stores[stores.night_enabled & stores.city.isin(cities)].shape[0]
store_cost = n_ns*n_nights*cs["night_store_cost_per_store_per_night_inr"]
if len(grp) < 2: store_cost *= d[d.is_night].shape[0] / max(o[o.since_launch & o.is_night & o.city.isin(cities) & o.week.between(*wk)].shape[0], 1)  # arm's share
cm_total = d.margin_pre_store.sum()-store_cost; n = len(d)
nc = d[d.is_night & d.since_launch].groupby("customer_id").size()
repeat = (nc >= 2).mean()*100 if len(nc) else np.nan

k = st.columns(6)
k[0].metric("Orders", f"{n:,}"); k[1].metric("GMV (Rs M)", f"{d.gmv.sum()/1e6:,.2f}"); k[2].metric("AOV (Rs)", f"{d.gmv.mean():,.0f}")
k[3].metric("Margin / order (Rs)", f"{cm_total/n:,.1f}"); k[4].metric("Night repeat rate", "n/a" if np.isnan(repeat) else f"{repeat:.1f}%")
k[5].metric("On-time %", f"{d.on_time.mean()*100:.1f}%")
st.caption("Margin / order = 22% of (GMV - discount) + delivery fee - rider (by hour) - Rs7 packaging - night store cost (Rs2,300 x night-enabled stores x nights, incl. empty store-nights). Repeat rate = customers with >=1 night order who placed >=2.")

t1, t2, t3, t4, t5, t6 = st.tabs(["Trend", "City & hour band", "Hour of day", "Store drill-down", "4-week forecast", "Ask the data"])
with t1:
    w = d.groupby(["week", d.is_night.map({True: "night", False: "day"})]).agg(orders=("order_id", "count"), gmv=("gmv", "sum"), aov=("gmv", "mean"), on_time=("on_time", "mean")).reset_index()
    m = st.selectbox("Metric", ["orders", "gmv", "aov", "on_time"]); st.plotly_chart(px.line(w, x="week", y=m, color="is_night", markers=True), width='stretch')
with t2:
    rows = []
    for (c, b), g in d.groupby(["city", "hour_band"], observed=True):
        sc_ = 0
        if b == "Night 00-04" and since:
            sc_ = stores[stores.night_enabled & (stores.city == c)].shape[0]*wk_nights(*wk)*cs["night_store_cost_per_store_per_night_inr"]
        rows.append(dict(city=c, hour_band=b, orders=len(g), gmv=g.gmv.sum(), aov=g.gmv.mean(),
                         margin_per_order=(g.margin_pre_store.sum()-sc_)/len(g), on_time_pct=g.on_time.mean()*100))
    tab = pd.DataFrame(rows)
    st.dataframe(tab.round(1), width='stretch')
    st.plotly_chart(px.bar(tab, x="city", y="margin_per_order", color="hour_band", barmode="group"), width='stretch')
with t3:
    h = d.groupby("hour").agg(orders=("order_id", "count"), margin_pre_store=("margin_pre_store", "mean"), on_time=("on_time", "mean")).reset_index()
    st.plotly_chart(px.bar(h, x="hour", y="orders"), width='stretch'); st.dataframe(h.round(2), width='stretch')
with t4:
    s = d[d.is_night].groupby(["city", "store_id"]).agg(night_orders=("order_id", "count"), margin_pre_store=("margin_pre_store", "sum")).reset_index()
    s["store_cost"] = n_nights*cs["night_store_cost_per_store_per_night_inr"]; s["night_pnl"] = s.margin_pre_store-s.store_cost
    s["orders_per_night"] = s.night_orders/max(n_nights, 1); st.dataframe(s.round(1).sort_values("night_pnl"), width='stretch')

with t5:
    fc = pd.read_csv(ROOT/"outputs/forecast_4wk.csv", parse_dates=["date"]); fc = fc[fc.city.isin(cities)]
    sm = pd.read_csv(ROOT/"outputs/forecast_summary.csv")
    st.caption("28 nights after the data ends (23 Nov - 20 Dec). A = as run (free delivery for half the users, lift decaying to the fitted +4%); B = Rs25 night fee for everyone; C = as run with the lift fading to zero. Table = all cities, 80% interval for the 28-night total (p10 to p90).")
    day_ = fc.groupby(["scenario", "date"]).agg(forecast=("forecast", "sum"), lo80=("lo80", "sum"), hi80=("hi80", "sum")).reset_index()
    st.plotly_chart(px.line(day_, x="date", y="forecast", color="scenario"), width="stretch")
    st.dataframe(sm.rename(columns={"p10": "orders p10", "p50": "orders p50", "p90": "orders p90"}), width="stretch")
with t6:
    import os, sys; sys.path.insert(0, str(ROOT))
    from src import ask_data as AD
    try: key = st.secrets.get("ANTHROPIC_API_KEY", None)
    except Exception: key = None
    key = key or os.environ.get("ANTHROPIC_API_KEY")
    st.caption("Ask in plain English. " + ("AI mode: an LLM writes a read-only SQL query and explains the result." if key else "Offline mode (no API key set): matches your question to the 12 reference queries."))
    @st.cache_resource
    def _con(): return AD.connect()
    if "chat" not in st.session_state: st.session_state.chat = []
    for m in st.session_state.chat:
        with st.chat_message(m["role"]):
            st.write(m["content"])
            if m.get("sql"):
                with st.expander("SQL"): st.code(m["sql"], language="sql")
            if m.get("df") is not None: st.dataframe(m["df"], width="stretch")
    if q := st.chat_input("e.g. What is the night margin per order in Mumbai since launch?"):
        st.session_state.chat.append({"role": "user", "content": q})
        if key:
            try: r = AD.ask_llm(q, st.session_state.chat[:-1], _con(), key)
            except Exception as e: r = dict(sql=None, df=None, answer=f"The AI call failed ({type(e).__name__}).")
            msg = dict(role="assistant", content=r["answer"], sql=r["sql"], df=r["df"])
        else:
            hit = AD.offline_answer(q)
            msg = dict(role="assistant", content="No match in offline mode. Try asking about orders, net GMV, AOV, on-time, margin, repeat rate, refunds, duplicates or the experiment." if not hit else f"Closest reference query: {hit[0]}", sql=hit[1] if hit else None, df=pd.DataFrame(hit[2]) if hit else None)
        st.session_state.chat.append(msg); st.rerun()
