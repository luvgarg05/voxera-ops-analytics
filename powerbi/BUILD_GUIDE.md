# Building the Power BI dashboard (about 20–30 minutes)

Power BI Desktop is a Windows app, so the `.pbix` is built by you from the prepared tables.

## 1. Load the data
1. Open Power BI Desktop → **Get data → Text/CSV**.
2. Load all six files from `data/powerbi/`: `fact_calls`, `fact_alerts`, `fact_followups`, `fact_appointments`, `dim_patient`, `dim_date`.
3. In Power Query, check that `date`, `scheduled_date` and `visit_date` are type **Date**, then **Close & Apply**.

## 2. Relationships (Model view)
| From (many) | To (one) |
|---|---|
| `fact_calls[patient_key]`, `fact_alerts[patient_key]`, `fact_followups[patient_key]`, `fact_appointments[patient_key]` | `dim_patient[patient_key]` |
| `fact_calls[date]`, `fact_alerts[date]` | `dim_date[date]` |
| `fact_followups[scheduled_date]` | `dim_date[date]` (inactive is fine) |
| `fact_appointments[visit_date]` | `dim_date[date]` (inactive is fine) |

Mark `dim_date` as a date table (Table tools → Mark as date table → `date`).

## 3. Measures
Paste the measures from `DAX_measures.md`.

## 4. Report — one page, three rows
- **Slicer** at the top on `dim_patient[Source]` (Real / Simulated), set to single select. Always show which one is selected in the title.
- **Row 1, cards:** Open Alerts, Alert Repeat %, First Attempt Connect %, Follow-up Reach %, Duplicate Booking %.
- **Row 2:** clustered bar of `fact_alerts[category]` with Open Alerts and Distinct Problems; column chart of `fact_calls[attempt_number]` with Connect Rate %.
- **Row 3:** line chart of `dim_date[date]` with Connect Rate % (use Simulated); matrix of `dim_patient[risk_level]` × Follow-up Reach %.

## 5. Save
Save as `VOXERA_Ops.pbix` in `powerbi/`, export a PNG of the page to `figures/powerbi_dashboard.png`, and add it to the README.
