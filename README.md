# Zippto Night Owl: are late-night orders making or losing money?

Data Analyst (Gen AI) build. Everything reruns from the raw files.

```
pip install anthropic pandas numpy scipy statsmodels duckdb tabulate streamlit plotly matplotlib reportlab
python src/clean.py        # M1: cleaning + outputs/dq_log.csv, data/clean/orders_clean.csv.gz
python src/run_sql.py      # M3: runs sql/q01..q12 (DuckDB) -> outputs/answers.md
python src/experiment.py   # M4: randomisation, effects, CIs, novelty -> outputs/experiment_*.csv
python src/economics.py    # M2 + OR layer: margin by band/city, break-even, store selection, scenarios
python src/bonus_day_spillover.py   # bonus: do night users order more by day?
python src/bonus_forecast.py       # bonus: 4-week night demand forecast
python tests_ask_data.py           # bonus: tests for the 'ask the data' guardrails
streamlit run dashboard/app.py   # M5 dashboard (tabs include forecast and ask-the-data chat)
# optional AI mode for the chat: set ANTHROPIC_API_KEY (env var or Streamlit secret)
```
The raw `orders.csv` (37 MB) is not included: download the dataset from the brief and put `orders.csv` in `data/raw/` before running `src/clean.py`. The cleaned file is included, so the dashboard runs as is. Deliverables: `report/zippto_night_owl_report_with_memo.pdf` (CFO memo first, then the report), `outputs/`.

Headline: night CM per order -Rs 21.5 vs day +Rs 97.2; free delivery lift +14.9% but fades to 0 by week 16 at -Rs 25 per order.
