"""Bonus 3 - 'Ask the data' chat. Natural-language question -> guarded read-only DuckDB SQL -> answer.
With an Anthropic API key (env ANTHROPIC_API_KEY or Streamlit secret) an LLM writes the SQL and explains the result.
Without a key it falls back to a keyword router over the 12 reference queries, so the app never breaks."""
import os, re, json, glob
from pathlib import Path
import duckdb
ROOT = Path(__file__).resolve().parents[1]
MODEL = os.environ.get("ASK_DATA_MODEL", "claude-sonnet-4-6")
MAX_ROWS = 200
FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|export|import|install|load|pragma|call|set|read_csv\w*|read_parquet|read_json\w*|glob|http\w*|from_csv\w*|write\w*|shell|system)\b", re.I)

def connect():
    con = duckdb.connect()
    cs = json.load(open(ROOT/"data/raw/cost_sheet.json"))
    setup = open(ROOT/"sql/00_setup.sql").read().format(gm=cs["gross_margin_on_goods"], pack=cs["packaging_cost_per_order"], store_cost=cs["night_store_cost_per_store_per_night_inr"])
    con.execute(setup.replace("'data/", f"'{ROOT}/data/"))
    con.execute("CREATE VIEW customers AS SELECT * FROM read_csv_auto('%s/data/raw/customers.csv')" % ROOT)
    con.execute("SET enable_external_access=false")         # after loading: no more file or network access from user SQL
    return con

SCHEMA = """Tables (DuckDB). All data is CLEANED, DELIVERED orders only (timestamps in IST; city spellings fixed; duplicates/tests removed).
orders(order_id, customer_id, store_id, rider_id, city, order_ts_ist, source_system, gmv, discount, delivery_fee, promo_code, promised_minutes,
       delivered_minutes, on_time BOOLEAN, refund_amt (refunded GMV, 0 if none, tied to the ORIGINAL order), hour 0-23, hour_band, is_night BOOLEAN (00:00-03:59 IST),
       since_launch BOOLEAN (on/after 2026-09-28), week 1-16 (week 9 = launch week), night_enabled BOOLEAN, experiment_group 'control'|'free_delivery'|'unassigned')
econ = orders + daypart('night'|'day'), net_revenue, rider_cost, packaging, margin_before_store (contribution before the night store cost)
night_store_cost(city, n_night_stores, total_night_store_cost)   -- fixed cost since launch, Rs 2,300 per night-enabled store per night
stores(store_id, city, night_enabled)   assign(customer_id, experiment_group, assigned_at)   customers(customer_id, city, signup_date)
Rules: contribution margin per NIGHT order = (SUM(margin_before_store) - night store cost) / night orders; day orders carry no store cost.
Net GMV = gmv - refund_amt. Night repeat rate = customers with >=2 night orders / customers with >=1 night order (since launch).
Money is in Indian rupees. 'Since launch' means since_launch = TRUE unless the user asks for all weeks."""

def validate_sql(sql):
    s = sql.strip().rstrip(";").strip()
    if ";" in s: raise ValueError("Only one statement is allowed.")
    if not re.match(r"^(select|with)\b", s, re.I): raise ValueError("Only SELECT queries are allowed.")
    if FORBIDDEN.search(re.sub(r"'[^']*'", "''", s)): raise ValueError("That query uses a keyword or function that is not allowed.")
    return s

def run_sql(con, sql):
    s = validate_sql(sql)
    return con.execute(f"SELECT * FROM ({s}) LIMIT {MAX_ROWS}").df()

# ---- offline router over the reference answers (no API key needed)
ROUTES = [(r"duplicate", "q10"), (r"\butc\b", "q11"), (r"delivered orders|how many orders.*clean", "q01"), (r"net gmv", "q02"), (r"share|% of orders", "q03"),
          (r"\baov\b|average order value", "q04"), (r"on.?time", "q05"), (r"margin.*(city|worst|negative)|(worst|negative).*city|city.*(worst|negative|lowest)", "q07"), (r"margin|profit", "q06"),
          (r"repeat", "q08"), (r"refund", "q09"), (r"experiment|free.?delivery|lift|control", "q12")]
def offline_answer(question):
    ans = json.load(open(ROOT/"outputs/answers.json"))
    for pat, q in ROUTES:
        if re.search(pat, question, re.I):
            key = [k for k in ans if k.startswith(q)][0]; return key, ans[key]["sql"], ans[key]["result"]
    return None

def _client(api_key):
    import anthropic; return anthropic.Anthropic(api_key=api_key)

def ask_llm(question, history, con, api_key, client=None):
    """Returns dict(sql, df, answer). `client` can be injected for tests."""
    client = client or _client(api_key)
    sys = ("You are a careful data analyst answering questions about Zippto's night-delivery data. Write ONE DuckDB SELECT query that answers the question. "
           "Reply with JSON only: {\"sql\": \"...\", \"note\": \"one-line assumption\"}. If the question cannot be answered from the tables, reply {\"sql\": null, \"note\": \"why\"}.\n\n" + SCHEMA)
    msgs = [{"role": m["role"], "content": m["content"]} for m in history[-6:]] + [{"role": "user", "content": question}]
    r = client.messages.create(model=MODEL, max_tokens=700, system=sys, messages=msgs)
    txt = "".join(b.text for b in r.content if getattr(b, "type", "") == "text"); txt = re.sub(r"^```(?:json)?|```$", "", txt.strip(), flags=re.M).strip()
    try: plan = json.loads(txt)
    except Exception: return dict(sql=None, df=None, answer="I could not turn that into a query. Try rephrasing.")
    if not plan.get("sql"): return dict(sql=None, df=None, answer=plan.get("note", "That cannot be answered from this data."))
    err = None
    for _ in range(2):                                            # one self-repair attempt on SQL errors
        try: df = run_sql(con, plan["sql"]); break
        except Exception as e:
            err = str(e)[:300]; r = client.messages.create(model=MODEL, max_tokens=700, system=sys, messages=msgs+[{"role": "assistant", "content": txt}, {"role": "user", "content": f"That failed: {err}. Return corrected JSON."}])
            txt = "".join(b.text for b in r.content if getattr(b, "type", "") == "text"); txt = re.sub(r"^```(?:json)?|```$", "", txt.strip(), flags=re.M).strip()
            try: plan = json.loads(txt)
            except Exception: return dict(sql=None, df=None, answer="The query failed and could not be repaired.")
    else: return dict(sql=plan.get("sql"), df=None, answer=f"The query failed: {err}")
    prev = df.head(20).to_csv(index=False)
    r = client.messages.create(model=MODEL, max_tokens=400, system="Answer the question in 1-3 plain sentences using ONLY the query result. Quote the numbers exactly. Mention the assumption if relevant. Do not invent figures.",
                               messages=[{"role": "user", "content": f"Question: {question}\nAssumption: {plan.get('note','')}\nResult (first rows):\n{prev}"}])
    return dict(sql=plan["sql"], df=df, answer="".join(b.text for b in r.content if getattr(b, "type", "") == "text"))
