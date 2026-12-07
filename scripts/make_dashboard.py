"""Builds dashboard/index.html: a single self-contained, filterable dashboard.

Row-level (anonymised) records are embedded as compact arrays so every chart
can be re-computed in the browser when the filters change.
"""
import sqlite3, json, pathlib, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
db = sqlite3.connect(ROOT / "data/voxera_ops.db")
q = lambda s: pd.read_sql(s, db)

def pack(prefix):
    real = prefix == "real"
    pts = q(f"select patient_key, condition_group, risk_level from {prefix}_patients")
    calls = q(f"select * from {prefix}_calls"); alerts = q(f"select * from {prefix}_alerts")
    tasks = q(f"select * from {prefix}_followup_tasks"); appts = q(f"select * from {prefix}_appointments")
    if real:
        alerts = alerts[(alerts.status == "open") & (alerts.is_test_call == 0)]
        appts = appts.assign(is_duplicate=appts.groupby(["patient_key", "visit_date"]).cumcount().gt(0).astype(int),
                             reminder_reached=(appts.reminders_reached > 0).astype(int))
        tasks = tasks.assign(attempted=(tasks.attempts_used > 0).astype(int))
    else:
        calls = calls.assign(is_followup_call=1)
        tasks = tasks.assign(attempted=1)
    # patients that appear in activity but were deleted from the app
    seen = set(calls.patient_key) | set(alerts.patient_key) | set(tasks.patient_key) | set(appts.patient_key)
    missing = sorted(seen - set(pts.patient_key))
    pts = pd.concat([pts, pd.DataFrame({"patient_key": missing, "condition_group": "Not recorded", "risk_level": "unknown"})], ignore_index=True)
    pidx = {k: i for i, k in enumerate(pts.patient_key)}
    conds = sorted(pts.condition_group.unique()); risks = [r for r in ["low", "medium", "high", "critical", "unknown"] if r in set(pts.risk_level)]
    dates = sorted(set(calls.date) | set(alerts.date) | set(tasks.scheduled_date) | set(appts.visit_date))
    didx = {d: i for i, d in enumerate(dates)}
    wd = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    outcomes = sorted(calls.outcome.unique(), key=lambda o: (o != "Conversation", o))
    cats = sorted(alerts.category.unique())
    groups = {g: i for i, g in enumerate(alerts.problem_group.unique())}
    return {
        "label": "Real data (Oct–Dec 2026)" if real else "Simulated month (Jan 2027)",
        "real": real,
        "dates": dates, "conds": conds, "risks": risks, "outcomes": outcomes, "cats": cats,
        "patients": [[conds.index(c), risks.index(r)] for c, r in zip(pts.condition_group, pts.risk_level)],
        "patientKeys": pts.patient_key.tolist(),
        # call: [day, hour, weekday, attempt(0 if not follow-up), outcome, connected, patient]
        "calls": [[didx[r.date], int(r.hour), wd.index(r.weekday), int(r.attempt_number) if r.is_followup_call and pd.notna(r.attempt_number) else 0,
                   outcomes.index(r.outcome), int(r.connected), pidx[r.patient_key]] for r in calls.itertuples()],
        # alert: [day, category, problem group, patient]
        "alerts": [[didx[r.date], cats.index(r.category), groups[r.problem_group], pidx[r.patient_key]] for r in alerts.itertuples()],
        # task: [day, attempted, reached, patient]
        "tasks": [[didx[r.scheduled_date], int(r.attempted), int(r.reached_patient), pidx[r.patient_key]] for r in tasks.itertuples()],
        # appointment: [day, duplicate, reminder reached, patient]
        "appts": [[didx[r.visit_date], int(r.is_duplicate), int(r.reminder_reached), pidx[r.patient_key]] for r in appts.itertuples()],
    }

data = {"real": pack("real"), "sim": pack("sim")}
html = (ROOT / "scripts/dashboard_template.html").read_text().replace("__DATA__", json.dumps(data, separators=(",", ":")))
(ROOT / "dashboard/index.html").write_text(html)
print("dashboard written", len(html) // 1024, "KB")
