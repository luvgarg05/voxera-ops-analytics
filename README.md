# VOXERA Operations Analytics

**Is an AI follow-up operation actually reaching hospital patients, and is the care team's alert queue telling them what matters?**

[VOXERA](https://voxera-mu.vercel.app) is an AI voice agent that phones patients after discharge, listens for pain and distress, and alerts the care team. This project analyses VOXERA's own operational data (calls, alerts, follow-up tasks and AI-booked appointments) to find where the operation breaks down, and recommends fixes.

![Dashboard, real data](figures/dashboard_real.png)

## Key findings (real data)

| # | Finding | Number |
|---|---|---|
| 1 | **Two-thirds of the alert queue is noise.** 54 open alerts were only 18 distinct problems: the same patient's issue was raised again on every call. | 67% repeats |
| 2 | **Same-day retries barely work.** Follow-up calls connect 46% of the time on the first attempt, 13% on the second and 8% on the third. | 46% → 8% |
| 3 | **Most follow-ups never reach the patient.** Only 2 of 29 scheduled follow-ups were completed; 5 more sat as "scheduled" for up to 12 days after their date, because the phone line had stopped working and nothing flagged it. | 7% reached |
| 4 | **Appointment reminders never landed.** 17 reminder calls were planned for 12 AI-booked appointments; none reached the patient. | 0 of 17 |
| 5 | **The AI double-booked.** 5 of 12 AI-booked slots were a second slot for the same patient on the same day. | 42% duplicates |
| 6 | **Pain is the top clinical alert.** After missed follow-ups, "pain reported" is the biggest alert category (17 of 54 open alerts). | 31% of queue |

## Recommendations
1. **Show one alert row per problem** (patient + kind of issue) with a repeat count. This cuts the queue by about two-thirds without hiding anything. *Implemented in VOXERA as a result of this analysis.*
2. **Move retries to a different time or day** instead of retrying within the same hour.
3. **Alert on overdue follow-ups**, so a broken phone line can't silently stop patient calls.
4. **Block same-day duplicate bookings** for the same patient, and confirm the booking on the call itself since reminder calls aren't reaching patients.

## At hospital scale (simulated)
The real data is small because it was collected while VOXERA was being built and tested. To show the dashboard at realistic volume, `scripts/simulate_month.py` generates a **simulated** January 2027 for a 400-patient hospital, using the rates measured in the real data (connection rate by attempt, alert mix, repeat rate, duplicate-booking rate). In that simulated month, 2,124 alerts are only 852 distinct problems, and 39.5% of patients are reached in fewer than half of their follow-ups. **Simulated figures are always labelled and are not presented as real results.**

![Dashboard, simulated month](figures/dashboard_simulated.png)

## What's in the repo
| Path | What it is |
|---|---|
| `data/real/` | Anonymised live data: 185 calls, 182 alerts, 29 follow-up tasks, 12 appointments, 16 patients |
| `data/simulated/` | Simulated month (clearly labelled) |
| `data/powerbi/` | Star schema for Power BI: 4 fact tables + patient and date dimensions |
| `data/voxera_ops.db` | SQLite database with every table (`real_*`, `sim_*`) |
| `sql/analysis.sql` | 10 business questions answered in SQL (CTEs, joins, conditional aggregates) |
| `notebooks/voxera_ops_analysis.ipynb` | Python (pandas, matplotlib) analysis with charts and recommendations |
| `dashboard/index.html` | Interactive dashboard: Real / Simulated switch; filters for condition, risk level and dates; auto-written insights; alert-queue, follow-up funnel, attempt, weekday × hour heatmap, daily trend, risk and outcome charts; table of most-repeated problems |
| `powerbi/` | DAX measures and a step-by-step Power BI build guide |
| `scripts/` | Reproducible pipeline: anonymise → simulate → load SQLite → dashboard → Power BI tables |

## Privacy
Raw exports are never committed. `scripts/build_dataset.py` replaces every patient, task and call ID with a neutral key (P01, T01, C001…), drops names, phone numbers, call summaries and patient quotes, buckets alert reasons into categories, and fails if anything that looks like a phone number or an original ID survives.

## Definitions
- **Connected call:** a call that became a conversation of 10 seconds or more.
- **Repeat alert:** an open alert for a patient who already has an open alert of the same kind (same rule the VOXERA app uses).
- **Duplicate booking:** a second AI-booked slot for the same patient on the same day.

## Reproduce
```bash
pip install pandas matplotlib nbconvert ipykernel
python scripts/load_sqlite.py          # builds data/voxera_ops.db from the CSVs
sqlite3 data/voxera_ops.db < sql/analysis.sql
jupyter nbconvert --to notebook --execute notebooks/voxera_ops_analysis.ipynb
python scripts/make_dashboard.py       # rebuilds dashboard/index.html
python scripts/make_powerbi_tables.py  # rebuilds data/powerbi/
```
`build_dataset.py` needs the raw VOXERA exports, which are not included.

**Tools:** SQL (SQLite), Python (pandas, NumPy, matplotlib), Chart.js, Power BI (DAX).
