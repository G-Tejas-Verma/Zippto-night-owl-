import json, pandas as pd, types
from src import ask_data as A
# --- guardrails
ok = ["select count(*) from orders", "WITH x AS (SELECT 1) SELECT * FROM x", "select city, sum(gmv) from orders group by 1;"]
bad = ["drop table orders", "select 1; select 2", "select * from read_csv_auto('/etc/passwd')", "copy orders to 'x.csv'", "update orders set gmv=0", "pragma database_list", "select * from orders; delete from orders"]
for q in ok: A.validate_sql(q)
for q in bad:
    try: A.validate_sql(q); raise SystemExit("NOT BLOCKED: "+q)
    except ValueError: pass
con = A.connect()
print("rows:", A.run_sql(con, "select count(*) n from orders").n[0])
# external access really off
try: con.execute("select * from read_csv_auto('/etc/hostname')"); raise SystemExit("external access not blocked")
except Exception as e: print("external access blocked:", type(e).__name__)
# --- offline router
for q in ["What is the refund rate?", "how many duplicate rows", "which city has the worst night margin?", "on-time percentage", "tell me a joke"]:
    r = A.offline_answer(q); print(q, "->", r[0] if r else None)
# --- LLM path with a fake client (no network)
class Fake:
    def __init__(s): s.n = 0; s.messages = s
    def create(s, **k):
        s.n += 1; T = lambda t: types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=t)])
        if s.n == 1: return T(json.dumps({"sql": "select city, round(sum(gmv-refund_amt)) net_gmv from orders where since_launch group by 1 order by 2 desc", "note": "since launch"}))
        return T("Bengaluru has the highest net GMV since launch.")
out = A.ask_llm("net gmv by city?", [], con, "x", client=Fake()); print(out["answer"]); print(out["df"].to_string(index=False))
# malicious SQL from the model is blocked
class Evil(Fake):
    def create(s, **k):
        s.n += 1; T = lambda t: types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=t)])
        return T(json.dumps({"sql": "drop table orders", "note": ""})) if s.n <= 2 else T("x")
print(A.ask_llm("delete everything", [], con, "x", client=Evil())["answer"])
