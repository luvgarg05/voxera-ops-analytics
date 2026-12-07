"""
SIMULATED DATA — not real patients or calls.

Generates one month (January 2027) of follow-up operations for a mid-size
hospital so the dashboard can be shown at realistic volume. Every rate below
is taken from the real VOXERA data in data/real/ (see README, "How the
simulation is calibrated"); nothing here is presented as a real result.
"""
import csv, random, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
random.seed(2027)

N_PATIENTS = 400
START = datetime.date(2027, 1, 1)
DAYS = 31
# Calibrated from data/real/calls.csv (follow-up calls by attempt number)
CONNECT_BY_ATTEMPT = {1: 0.46, 2: 0.13, 3: 0.08}
# Real calls connected more often early morning / evening than mid-afternoon
HOUR_WEIGHT = {9: 1.15, 10: 1.0, 11: 0.95, 12: 1.0, 13: 0.9, 14: 0.8, 15: 0.7, 16: 0.55, 17: 0.6, 18: 0.95, 19: 1.2}
# Share of conversations that raise each alert category (real open-alert mix)
ALERT_MIX = {"Pain reported": 0.17, "Frustration": 0.08, "Distress / escalation": 0.06}
REPEAT_ALERT_PROB = 0.65    # real data: 54 open alerts were only 18 problems
DUP_BOOKING_PROB = 0.40     # real data: 5 of 12 AI bookings were same-day duplicates
REMINDER_REACH = 0.46       # first-attempt connect rate applied to reminder calls

conditions = ["Post-surgical", "Cardiac", "Diabetes", "Maternity", "Orthopaedic", "Mental health"]
risk_levels = ["low", "low", "low", "medium", "medium", "high", "critical"]
patients = [{"patient_key": f"S{i:03d}", "condition_group": random.choice(conditions),
             "risk_level": random.choice(risk_levels), "source": "simulated"} for i in range(1, N_PATIENTS + 1)]

calls, tasks, alerts, appts = [], [], [], []
open_problem = {}
for p in patients:
    # each patient gets a follow-up every 3-5 days during the month
    day = random.randint(0, 3)
    while day < DAYS:
        date = START + datetime.timedelta(days=day)
        tkey = f"ST{len(tasks) + 1:04d}"
        hour = random.choice(list(HOUR_WEIGHT))
        reached = False
        for attempt in (1, 2, 3):
            h = min(19, hour + (attempt - 1))
            pr = CONNECT_BY_ATTEMPT[attempt] * HOUR_WEIGHT.get(h, 1)
            ok = random.random() < pr
            calls.append({"call_key": f"SC{len(calls) + 1:05d}", "patient_key": p["patient_key"],
                          "date": date.isoformat(), "hour": h, "weekday": date.strftime("%a"),
                          "attempt_number": attempt, "followup_task_key": tkey,
                          "outcome": "Conversation" if ok else random.choice(["No answer", "No answer", "Busy", "Voicemail"]),
                          "connected": int(ok), "duration_s": round(random.uniform(45, 240), 0) if ok else 0,
                          "source": "simulated"})
            if ok:
                reached = True
                for cat, prob in ALERT_MIX.items():
                    if random.random() < prob * (1.6 if p["risk_level"] in ("high", "critical") else 1):
                        key = (p["patient_key"], cat)
                        repeat = key in open_problem and random.random() < REPEAT_ALERT_PROB
                        group = open_problem.get(key) if repeat else f"SG{len(open_problem) + 1:04d}"
                        open_problem[key] = group
                        alerts.append({"alert_key": f"SA{len(alerts) + 1:04d}", "patient_key": p["patient_key"],
                                       "date": date.isoformat(), "category": cat,
                                       "priority": "high" if cat != "Frustration" else "normal",
                                       "problem_group": group, "is_repeat": int(repeat), "source": "simulated"})
                if random.random() < 0.12:  # booked a doctor's visit on this call
                    n = 2 if random.random() < DUP_BOOKING_PROB else 1
                    for k in range(n):
                        appts.append({"appointment_key": f"SAP{len(appts) + 1:04d}", "patient_key": p["patient_key"],
                                      "visit_date": (date + datetime.timedelta(days=2)).isoformat(),
                                      "is_duplicate": int(k > 0),
                                      "reminder_reached": int(random.random() < REMINDER_REACH),
                                      "source": "simulated"})
                break
        if not reached:
            alerts.append({"alert_key": f"SA{len(alerts) + 1:04d}", "patient_key": p["patient_key"],
                           "date": date.isoformat(), "category": "Missed follow-up", "priority": "normal",
                           "problem_group": open_problem.setdefault((p["patient_key"], "Missed follow-up"), f"SG{len(open_problem) + 1:04d}"),
                           "is_repeat": int((p["patient_key"], "Missed follow-up") in open_problem and any(a["patient_key"] == p["patient_key"] and a["category"] == "Missed follow-up" for a in alerts)),
                           "source": "simulated"})
        tasks.append({"task_key": tkey, "patient_key": p["patient_key"], "scheduled_date": date.isoformat(),
                      "reached_patient": int(reached), "attempts_used": sum(1 for c in calls if c["followup_task_key"] == tkey),
                      "source": "simulated"})
        day += random.randint(3, 5)

def write(name, rows):
    with open(ROOT / "data/simulated" / f"{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(f"{name}: {len(rows)} rows (SIMULATED)")

for name, rows in [("patients", patients), ("calls", calls), ("followup_tasks", tasks), ("alerts", alerts), ("appointments", appts)]:
    write(name, rows)
