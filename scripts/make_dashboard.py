"""Builds dashboard/index.html (single self-contained page) from data/voxera_ops.db."""
import sqlite3, json, pathlib, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
db = sqlite3.connect(ROOT / "data/voxera_ops.db")
q = lambda s: pd.read_sql(s, db)

def view(prefix):
    real = prefix == "real"
    a = q(f"select * from {prefix}_alerts"); c = q(f"select * from {prefix}_calls"); t = q(f"select * from {prefix}_followup_tasks"); ap = q(f"select * from {prefix}_appointments")
    if real:
        a = a[(a.status == "open") & (a.is_test_call == 0)]
        fu = c[c.is_followup_call == 1]
    else:
        fu = c
    cat = a.groupby("category").agg(alerts=("alert_key", "count"), problems=("problem_group", "nunique")).sort_values("alerts", ascending=False)
    att = fu.groupby("attempt_number").connected.agg(["count", "mean"])
    if real:
        dup = ap.groupby(["patient_key", "visit_date"]).size(); dup_extra = int((dup[dup > 1] - 1).sum())
        rem_planned, rem_reached = int(ap.reminder_calls.sum()), int(ap.reminders_reached.sum())
        reached_tasks = int(t.reached_patient.sum())
        outcomes = c.outcome.value_counts()
        trend = None
    else:
        dup_extra = int(ap.is_duplicate.sum()); rem_planned = len(ap); rem_reached = int(ap.reminder_reached.sum())
        reached_tasks = int(t.reached_patient.sum())
        outcomes = c.outcome.value_counts()
        d = c.groupby("date").connected.mean().mul(100).round(1)
        trend = {"labels": [x[5:] for x in d.index], "values": d.tolist()}
    n_alerts, n_problems = len(a), int(a.problem_group.nunique())
    return {
        "kpis": [
            {"label": "Open alerts" if real else "Alerts raised", "value": f"{n_alerts}", "sub": f"only {n_problems} distinct problems"},
            {"label": "Alert repeats", "value": f"{100*(n_alerts-n_problems)/n_alerts:.0f}%", "sub": "same patient, same issue"},
            {"label": "1st-call connect rate", "value": f"{100*att.loc[1,'mean']:.0f}%", "sub": f"vs {100*att.loc[3,'mean']:.0f}% on the 3rd try"},
            {"label": "Follow-ups that reached patient", "value": f"{reached_tasks} / {len(t)}", "sub": f"{100*reached_tasks/len(t):.0f}% of scheduled follow-ups"},
            {"label": "Reminder calls reached", "value": f"{rem_reached} / {rem_planned}", "sub": "appointment reminders"},
            {"label": "Duplicate bookings", "value": f"{dup_extra}", "sub": f"{100*dup_extra/len(ap):.0f}% of AI-booked slots"},
        ],
        "categories": {"labels": cat.index.tolist(), "alerts": cat.alerts.tolist(), "problems": cat.problems.tolist()},
        "attempts": {"labels": [f"Attempt {int(i)}" for i in att.index], "rates": (100*att["mean"]).round(1).tolist(), "counts": att["count"].astype(int).tolist()},
        "outcomes": {"labels": outcomes.index.tolist(), "values": outcomes.tolist()},
        "trend": trend,
    }

data = {"real": view("real"), "sim": view("sim")}
html = (ROOT / "scripts/dashboard_template.html").read_text().replace("__DATA__", json.dumps(data))
(ROOT / "dashboard/index.html").write_text(html)
print("dashboard written", len(html), "bytes")
