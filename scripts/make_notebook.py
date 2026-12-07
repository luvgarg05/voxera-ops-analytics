import nbformat as nbf
nb = nbf.v4.new_notebook()
md = lambda s: nbf.v4.new_markdown_cell(s)
code = lambda s: nbf.v4.new_code_cell(s)
nb.cells = [
md("""# VOXERA Operations Analytics

**Question:** VOXERA is an AI voice agent that phones hospital patients after discharge. Is the follow-up operation actually reaching patients, and is the care team's alert queue telling them what matters?

**Data:**
- `data/real/` — anonymised live data from VOXERA (Oct–Dec 2026): 185 calls, 182 alerts, 29 follow-up tasks, 12 AI-booked appointments. Collected while the product was being built and tested, so volumes are small.
- `data/simulated/` — **simulated** January 2027 for a 400-patient hospital, calibrated to the real rates, used only to show the dashboard at scale. Simulated results are always labelled."""),
code("""import sqlite3, pandas as pd, matplotlib.pyplot as plt
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
BLUE, GREY, ORANGE = "#2F5BD3", "#A3ACB9", "#D9480F"
db = sqlite3.connect("../data/voxera_ops.db")
q = lambda sql: pd.read_sql(sql, db)
calls, alerts = q("select * from real_calls"), q("select * from real_alerts")
tasks, appts = q("select * from real_followup_tasks"), q("select * from real_appointments")
print(len(calls), "calls |", len(alerts), "alerts |", len(tasks), "follow-up tasks |", len(appts), "appointments")"""),
md("## 1. Two-thirds of the open alert queue is repeats\nAn alert is a *repeat* when the same patient already has an open alert of the same kind (same rule the app uses)."),
code("""real_open = alerts[(alerts.status == "open") & (alerts.is_test_call == 0)]
n, groups = len(real_open), real_open.problem_group.nunique()
print(f"{n} open alerts = {groups} distinct problems -> {100*(n-groups)/n:.1f}% are repeats")
by_cat = real_open.groupby("category").agg(alerts=("alert_key", "count"), problems=("problem_group", "nunique")).sort_values("alerts")
ax = by_cat.plot.barh(color=[GREY, BLUE], figsize=(7, 3.2), width=0.75)
ax.set_title("Open alerts vs distinct problems (real data)", loc="left"); ax.set_xlabel("count"); ax.set_ylabel("")
plt.tight_layout(); plt.savefig("../figures/1_alert_repeats.png"); plt.show()"""),
md("## 2. Retrying the same day barely helps\nFollow-up calls are retried up to 3 times a day. Connection = a real conversation of 10 s or more."),
code("""fu = calls[calls.is_followup_call == 1].astype({"attempt_number": int})
by_attempt = fu.groupby("attempt_number").connected.agg(calls="count", rate="mean")
print((by_attempt.assign(rate=lambda d: (100*d.rate).round(1))))
ax = (100*by_attempt.rate).plot.bar(color=[BLUE, GREY, GREY], figsize=(5.5, 3.2), rot=0)
for i, v in enumerate(100*by_attempt.rate): ax.text(i, v + 1, f"{v:.0f}%", ha="center")
ax.set_title("Connection rate by attempt (real follow-up calls)", loc="left"); ax.set_xlabel("attempt number"); ax.set_ylabel("% connected")
plt.tight_layout(); plt.savefig("../figures/2_attempts.png"); plt.show()"""),
md("## 3. Follow-ups, reminders and bookings"),
code("""print("Follow-up tasks:", tasks.status.value_counts().to_dict())
overdue = tasks[(tasks.status == "scheduled") & (tasks.scheduled_date < "2026-12-07")]
print(f"Overdue backlog: {len(overdue)} tasks still 'scheduled', oldest due {overdue.scheduled_date.min()}")
print(f"Reminder calls planned: {appts.reminder_calls.sum()}, reached the patient: {appts.reminders_reached.sum()}")
per_day = appts.groupby(["patient_key", "visit_date"]).size()
extra = (per_day[per_day > 1] - 1).sum()
print(f"Duplicate bookings: {extra} of {len(appts)} AI-booked slots ({100*extra/len(appts):.1f}%) are a second slot for the same patient on the same day")"""),
md("## 4. Simulated month at hospital scale (SIMULATED DATA)\n400 patients, January 2027, generated with the real rates above. Shows what the same patterns would cost at volume."),
code("""s_alerts, s_tasks, s_calls = q("select * from sim_alerts"), q("select * from sim_followup_tasks"), q("select * from sim_calls")
print(f"SIMULATED: {len(s_alerts)} alerts raised = {s_alerts.problem_group.nunique()} distinct problems "
      f"({100*(1-s_alerts.problem_group.nunique()/len(s_alerts)):.0f}% repeats)")
reach = s_tasks.groupby("patient_key").reached_patient.mean()
print(f"SIMULATED: {100*(reach < 0.5).mean():.1f}% of patients were reached in fewer than half of their follow-ups")
daily = s_calls.groupby("date").connected.mean().mul(100)
ax = daily.plot(color=BLUE, figsize=(7, 3)); ax.set_ylim(0, 60)
ax.set_title("SIMULATED: daily connection rate, Jan 2027", loc="left"); ax.set_ylabel("% connected"); ax.set_xlabel("")
plt.tight_layout(); plt.savefig("../figures/4_sim_daily.png"); plt.show()"""),
md("""## Recommendations
1. **Fold repeat alerts into one row per problem** (patient + kind of issue) with a count — the queue shrinks by about two-thirds without hiding anything. *(Shipped in VOXERA, PR #160.)*
2. **Move the 2nd and 3rd attempt to a different time or day.** Same-day retries connect 13% and 8% of the time vs 46% for the first call.
3. **Alert when scheduled follow-ups go overdue.** Five tasks sat as "scheduled" for 10+ days after the phone line stopped working and nobody was told.
4. **Block a second booking for the same patient on the same day** — 42% of AI-booked slots were duplicates, and every reminder call failed to reach the patient, so those slots would likely have been no-shows."""),
]
nbf.write(nb, "notebooks/voxera_ops_analysis.ipynb")
