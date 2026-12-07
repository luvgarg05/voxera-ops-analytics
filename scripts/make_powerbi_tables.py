"""Writes a Power BI-ready star schema to data/powerbi/ (real + simulated, with a Source column)."""
import pathlib, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
R, S, OUT = ROOT / "data/real", ROOT / "data/simulated", ROOT / "data/powerbi"
rd = lambda p, f: pd.read_csv(p / f)

calls = pd.concat([
    rd(R, "calls.csv").assign(Source="Real")[["call_key", "patient_key", "date", "hour", "weekday", "attempt_number", "is_followup_call", "outcome", "connected", "duration_s", "Source"]],
    rd(S, "calls.csv").assign(Source="Simulated", is_followup_call=1)[["call_key", "patient_key", "date", "hour", "weekday", "attempt_number", "is_followup_call", "outcome", "connected", "duration_s", "Source"]],
])
alerts = pd.concat([
    rd(R, "alerts.csv").query("is_test_call == 0").assign(Source="Real")[["alert_key", "patient_key", "date", "category", "priority", "status", "problem_group", "Source"]],
    rd(S, "alerts.csv").assign(Source="Simulated", status="open")[["alert_key", "patient_key", "date", "category", "priority", "status", "problem_group", "Source"]],
])
tasks = pd.concat([
    rd(R, "followup_tasks.csv").assign(Source="Real")[["task_key", "patient_key", "scheduled_date", "status", "attempts_used", "reached_patient", "Source"]],
    rd(S, "followup_tasks.csv").assign(Source="Simulated", status=lambda d: d.reached_patient.map({1: "completed", 0: "needs_review"}))[["task_key", "patient_key", "scheduled_date", "status", "attempts_used", "reached_patient", "Source"]],
])
ra = rd(R, "appointments.csv")
dup = ra.groupby(["patient_key", "visit_date"]).cumcount().gt(0).astype(int)
appts = pd.concat([
    ra.assign(Source="Real", is_duplicate=dup, reminder_reached=(ra.reminders_reached > 0).astype(int))[["appointment_key", "patient_key", "visit_date", "is_duplicate", "reminder_reached", "Source"]],
    rd(S, "appointments.csv").assign(Source="Simulated")[["appointment_key", "patient_key", "visit_date", "is_duplicate", "reminder_reached", "Source"]],
])
patients = pd.concat([
    rd(R, "patients.csv").assign(Source="Real")[["patient_key", "condition_group", "risk_level", "Source"]],
    rd(S, "patients.csv").assign(Source="Simulated")[["patient_key", "condition_group", "risk_level", "Source"]],
])
# patients seen in calls/alerts but since deleted from the app
known = set(patients.patient_key)
extra = sorted((set(calls.patient_key) | set(alerts.patient_key)) - known)
patients = pd.concat([patients, pd.DataFrame({"patient_key": extra, "condition_group": "Not recorded", "risk_level": "unknown", "Source": "Real"})])
dates = pd.DataFrame({"date": pd.date_range("2026-10-01", "2027-01-31").strftime("%Y-%m-%d")})
d = pd.to_datetime(dates.date)
dates = dates.assign(year=d.dt.year, month=d.dt.strftime("%b %Y"), month_num=d.dt.year * 100 + d.dt.month, weekday=d.dt.strftime("%a"), weekday_num=d.dt.weekday + 1)

for name, df in [("fact_calls", calls), ("fact_alerts", alerts), ("fact_followups", tasks), ("fact_appointments", appts), ("dim_patient", patients), ("dim_date", dates)]:
    df.to_csv(OUT / f"{name}.csv", index=False); print(name, len(df))
