# Zippto Night Owl: analysis report

## 1. Answer in one paragraph
Late-night orders **lose money**: contribution margin is **-Rs 21.5 per night order against +Rs 97.2 per day order**, about **-Rs 6.3 lakh over 56 nights**. The CFO is right on today's economics. Growth is partly right too: free delivery lifted night orders per user by **14.9%**, but the lift decayed from +37% in week 9 to zero by week 16, while every free order gave up a Rs 25 fee. Only Bengaluru (and Mumbai at about break-even) can cover the Rs 2,300 per store-night cost, and only with the fee restored.

## 2. M1 Data quality (all counts from `outputs/dq_log.csv`)
| Issue | Rows affected | Fix | Before to after |
|---|---|---|---|
| Mixed timezones: legacy_pos stamped UTC (trailing Z), app stamped IST | 102,224 | +5h30m to UTC rows. 17,710 rows would have changed night/day | 340,249 to 340,249 |
| City spellings (Bombay, mumbai, BLR, Bangalore, Gurgaon, Hyd and others) | 102,359 | Lowercase map to 4 cities | 13 spellings to 4 |
| Duplicate orders (same order_id, logged by both systems or twice) | 3,579 | Kept one row per order_id; all fields identical after tz fix | 330,121 to 326,542 |
| Duplicate refund rows | 123 | Kept one per refund id | 10,128 to 10,005 |
| Test orders (is_test, customer C_TEST_QA, GMV Rs 1) | 900 (917 raw) | Dropped | 326,542 to 325,642 |
| Cancelled orders | 8,661 | Dropped (delivered only) | 325,642 to 316,981 |
| Refunds as negative rows (id suffix -R, stamped exactly +6h) | 10,005 | Linked to original order; night/day taken from the original order | 0 orphans |

**Validation:** after cleaning there are 0 night orders before launch and 0 night orders at stores without night service. In the raw file there were 1,473 and 640, caused by refund rows stamped 6 hours late and by unconverted UTC times. A pre-launch night order is impossible, so this is a strong check that the fixes are right.

## 3. M3 The 12 answers (query files in `sql/`, results in `outputs/answers.md`)
| # | Question | Answer | Query |
|---|---|---|---|
| 1 | Delivered orders after cleaning | **316,981** | q01 |
| 2 | Net GMV by city since launch | 1 Bengaluru Rs 3,21,23,772; 2 Mumbai Rs 2,91,64,027; 3 Gurugram Rs 1,70,17,373; 4 Hyderabad Rs 1,68,15,853 | q02 |
| 3 | Night share of orders | **16.89%** (29,343 of 173,726) | q03 |
| 4 | AOV night / day | **Rs 475.08 / Rs 575.30** | q04 |
| 5 | On-time % night / day | **80.31% / 66.58%** | q05 |
| 6 | Contribution margin per order night / day | **-Rs 21.52 / +Rs 97.17** | q06 |
| 7 | City with most negative night margin | **Hyderabad, -Rs 52.14** (Gurugram -50.65, Mumbai -9.41, Bengaluru -1.77) | q07 |
| 8 | Night repeat rate | **85.72%** (7,687 of 8,968; 2+ night orders) | q08 |
| 9 | Refund rate night / day | **2.72% / 1.81%** | q09 |
| 10 | Duplicate order rows removed | **3,579** (plus 123 duplicate refund rows = 3,702 duplicate ids) | q10 |
| 11 | Raw rows stamped in UTC | **102,224** | q11 |
| 12 | Night orders per assigned user, free vs control | **0.7467 vs 0.6501, lift +14.85%** | q12 |

**Definitions where the brief leaves room.** Night store cost = 16 night stores x Rs 2,300 x 56 nights = Rs 20,60,800, spread over all night orders (so empty store-nights are included). Margin follows the cost sheet: 22% x (GMV - discount) + delivery fee, minus rider cost for the order's hour, minus Rs 7 packaging. Refunds are not deducted in Q6 (they are reported in Q9); deducting them only makes nights worse. Repeat rate counts night orders only. Refund rate attributes each refund to the original order's day or night.

## 4. M2 Unit economics
Per order, since launch (Rs):
| Hour band | Orders | Net revenue | Rider | Packaging | Store | **CM per order** |
|---|---|---|---|---|---|---|
| Night 00-04 | 29,343 | 113.7 | 58.0 | 7.0 | 70.2 | **-21.5** |
| Morning 06-12 | 30,545 | 138.6 | 34.0 | 7.0 | 0 | 97.6 |
| Afternoon 12-18 | 49,634 | 139.4 | 34.0 | 7.0 | 0 | 98.4 |
| Evening 18-22 | 49,548 | 138.8 | 34.0 | 7.0 | 0 | 97.8 |
| Late 22-24 | 14,656 | 139.0 | 42.0 | 7.0 | 0 | 90.0 |

Night net revenue is lower because the average basket is smaller (Rs 475 vs Rs 575), and rider cost is Rs 24 higher. By city (night): Bengaluru -1.8, Mumbai -9.4, Gurugram -50.7, Hyderabad -52.1 (full table in `outputs/margin_by_band_city.csv`). The gap between cities is volume, not margin per order: every city earns about Rs 48 per night order before store cost, but Bengaluru spreads Rs 5.15 lakh of store cost over 10,070 orders and Hyderabad over 5,061.

## 5. M4 Experiment readout (unit: assigned user, 42,000 users, zero-order users included)
**Randomisation.** Split 21,098 / 20,902 (sample-ratio p = 0.34); city mix balanced (p = 0.49); pre-launch orders per user 3.41 vs 3.41 (p = 0.83). Signup tenure differs by 3 days (p = 0.009); that is 0.03 standard deviations, tenure does not predict night orders, and adjusting for it leaves the effect unchanged (+0.097 orders per user).

| Metric (night, since launch) | Free | Control | Effect | 95% CI | p |
|---|---|---|---|---|---|
| Conversion (>=1 night order) | 21.53% | 21.18% | +1.7% | -1.9% to +5.4% | 0.38 |
| Night orders per user (frequency) | 0.7467 | 0.6501 | **+14.9%** | +10.2% to +19.8% | <0.001 |
| Night GMV per user | Rs 355 | Rs 309 | +15.1% | +10.3% to +20.2% | <0.001 |
| Margin per user before store cost | Rs 27.8 | Rs 40.3 | **-31.0%** | -34.2% to -27.5% | <0.001 |
| AOV per order (conditional) | Rs 475.5 | Rs 474.5 | +0.2% | Rs -4.2 to +6.2 | 0.71 |
| Margin per order before store cost (conditional) | Rs 37.3 | Rs 62.0 | -39.9% | Rs -25.9 to -23.6 | <0.001 |

Free delivery got existing night users to order more often; it did not bring in more night users, and it cost Rs 12.5 of margin per assigned user. Store cost is identical in both arms, so it drops out of this comparison.

**Novelty.** Weekly lift in night orders per user: wk 9 +37%, wk 10 +27%, wk 11 +12%, wk 12 +14%, wk 13 +10%, wk 14 +13%, wk 15 +7% (p = 0.06), wk 16 0% (p = 0.99). Trend -4.3 points per week (p = 0.002). The headline +14.9% therefore overstates the steady state. By city the lift is +10% to +22%; Hyderabad alone is not significant (p = 0.056). Day orders per user: +1.0% (p = 0.28), so no spillover.

**Could the result be wrong?** Yes: eight weeks is short; the week 15 to 16 drop might be noise; per-city and per-week cuts are many comparisons; the tenure p-value shows that large samples flag tiny differences; and users who see free delivery may shift orders between nights rather than create new ones.

## 6. Operations extension (Operational Research layer)
1. **Break-even volume.** Break-even orders per store-night = Rs 2,300 / margin per order before store cost. As run: 47. At the paid Rs 25 fee: 37. At free delivery: 62. Actual: 32.8 as run.
2. **Store selection (exact enumeration per city).** Under the paid fee and no demand transfer from closed stores, the profit-maximising set is all 4 stores in Bengaluru, 1 in Mumbai, none in Gurugram or Hyderabad (`outputs/store_selection_paid_fee.csv`). If closed stores' customers move to open ones, the model prefers one store per city, but it has no capacity limit, so treat that as an upper bound.
3. **Operating window.** If store cost scales with hours open, only 00:00-01:00 pays (+Rs 0.85 lakh); hours 1, 2 and 3 each lose (Rs 0.91, 2.56 and 3.69 lakh). The orders per store-hour fall from 13.7 to 3.3. Cost per hour is an assumption; the cost sheet gives only a per-night figure.
4. **Rider sizing (Erlang C).** With mean night delivery of 12.5 minutes, hour 0 (13.7 orders per store-hour) needs 4 riders to keep the chance of waiting near 45%, hour 3 (3.3 orders) needs 2. The cost sheet charges riders per order, so fixed staffing is not visible here; this is a sizing illustration, not a cost result.
5. **On-time caveat.** Night promises are 15 minutes, day promises 10. Only 28% of night orders arrive within 10 minutes against 67% by day.

## 7. M5 Dashboard
`dashboard/app.py` (Streamlit). Filters: city, hour band, week, experiment group, since-launch toggle. KPIs: orders, GMV, AOV, margin per order, night repeat rate, on-time %. Tabs: weekly trend, city by hour band, hour of day, store drill-down. Its figures match the SQL answers (for example, Hyderabad night margin -Rs 52.1).

## 8. M7 AI judgment
**Where AI helped:** profiling the messy file fast, spotting that duplicates came from two systems once timezones were fixed, writing the pipeline and the experiment code, and drafting the operations models.
**How I checked it:** every headline number is produced by a script I can rerun; SQL answers were reconciled with the pandas pipeline and the dashboard; the cleaning was validated by an impossible-case test (0 pre-launch night orders).
**Where it was wrong:** (1) the first cleaning log hard-coded a "1,091 byte-identical" duplicate count that did not match the 3,579 actually removed; I replaced it with computed values. (2) A first reading of the tenure imbalance (p = 0.009) could have been waved through as "randomisation is fine"; I measured its size and re-ran the effect with adjustment. (3) The store-selection model with demand transfer says "keep one store per city" because it has no capacity limit; I flagged it as an upper bound instead of a recommendation. *(Replace or add to these with cases you saw yourself.)*

## 10. Bonus analyses
**Do night users order more during the day too? No evidence.** Night users are heavier users to begin with, so a raw comparison misleads. I compared each user's day orders in the 8 weeks before and after launch, matched on pre-launch day orders. Night users went from 3.45 to 3.44 day orders per user (-0.4%); other users from 3.40 to 3.44 (+1.1%). Matched difference-in-differences: **-0.03 day orders per user (95% CI -0.09 to +0.02)**. The randomised check agrees: free-delivery users placed 3.454 day orders against 3.421 (+0.033, CI -0.026 to +0.091, p = 0.28). More night orders (6 or more) did not go with more day orders either. Night ordering adds volume but does not lift daytime habit.

**4-week night demand forecast (23 Nov to 20 Dec, 28 nights).** Model: control-arm demand (quasi-Poisson regression on trend and day of week) times a free-delivery lift that decays over time (fitted lift: +34% shrinking at 0.4 per week toward an asymptote of +4%). City split uses the last 4 weeks. Intervals come from 4,000 simulations. In a backtest on the last 14 nights, this model had a daily error of 3.5% against 3.6% for "repeat the last 7 nights" and 4.5% for a plain trend model, so the gain over naive is small and daily noise is about 4%.
| Scenario | Night orders, 28 nights (80% range) | Orders per store-night | Night profit, 28 nights |
|---|---|---|---|
| A. As run (free delivery for half the users) | 14,528 (13,922 to 15,293) | 32.4 | -Rs 3.23 lakh |
| B. Rs 25 night fee for everyone | 14,152 (13,629 to 14,684) | 31.6 | -Rs 1.53 lakh |
| C. As run, free-delivery lift fades to zero | 14,220 (13,656 to 14,937) | 31.7 | -Rs 3.25 lakh |

The last 28 nights actually had 14,280 orders, so the forecast is flat. Ending free delivery costs about 2.6% of night volume (A vs B) but halves the loss. Demand per store-night stays near 32, below the 37 needed with the fee, so volume alone does not rescue nights. Chart: `outputs/forecast_4wk.png`; detail by day and city: `outputs/forecast_4wk.csv`.

**"Ask the data" chat.** The dashboard's last tab (`src/ask_data.py`). With an Anthropic API key (Streamlit secret `ANTHROPIC_API_KEY`) an LLM turns the question into one DuckDB SELECT over the cleaned tables, the app runs it, and the LLM explains the result using only the returned numbers; the SQL is always shown. Guardrails: SELECT-only, one statement, blocked keywords, file and network access switched off after loading, 200-row cap, one automatic repair attempt. Without a key it answers from the 12 reference queries. Tested with `python tests_ask_data.py` (blocked statements, offline routing, and the LLM path with a stand-in client). The live LLM call has not been run here, because no API key was available.

## 9. Limitations
Eight weeks of night data; no store locations or rider capacity data; refunds excluded from margin; the cost per store-night treated as fixed.
