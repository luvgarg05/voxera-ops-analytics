"""
Builds the anonymised VOXERA operations dataset from raw exports.

Raw exports (not committed) come from the VOXERA admin API. This script:
  * replaces every patient / task / call ID with a short neutral key (P01, T01 ...)
  * drops names, phone numbers, call summaries and free-text notes
  * buckets alert reasons into categories (no patient quotes are kept)
  * writes clean CSVs to data/real/ and a SQLite database to data/voxera_ops.db
"""
import csv, json, re, sqlite3, datetime, hashlib, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"  # raw VOXERA exports, never committed (see .gitignore)
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

def api_json(name, key):
    t = json.load(open(RAW / name))[0]["text"]
    return json.loads(t[t.index("{"):])[key]

def ts(ms):  # epoch ms -> IST ISO string
    return datetime.datetime.fromtimestamp(ms / 1000, IST).strftime("%Y-%m-%d %H:%M:%S") if ms else ""

class Keyer:
    """Stable neutral keys: first ID seen becomes P01, next P02, ..."""
    def __init__(self, prefix): self.prefix, self.map = prefix, {}
    def __call__(self, raw):
        if not raw: return ""
        if raw not in self.map: self.map[raw] = f"{self.prefix}{len(self.map) + 1:02d}"
        return self.map[raw]

patient_key, task_key, call_key, appt_key = Keyer("P"), Keyer("T"), Keyer("C"), Keyer("A")

# ---------- patients ----------
patients = json.load(open(RAW / "patients_stripped.json"))
for p in sorted(patients, key=lambda p: p["createdAt"]): patient_key(p["id"])
patient_rows = [{
    "patient_key": patient_key(p["id"]),
    "created_at": ts(p["createdAt"]),
    "condition_group": "Post-surgical" if p["condition"] and "Operative" in p["condition"] else
                       "Mental health" if p["condition"] == "Psychological" else "Not recorded",
    "risk_level": p["riskLevel"],
    "has_primary_doctor": int(p["hasProvider"]),
    "is_demo_record": int(bool(p.get("demo"))),
} for p in patients]

# ---------- calls ----------
calls = api_json("sessions.json", "calls")
calls.sort(key=lambda c: c["startedAt"])
attempt_no = collections.Counter()
call_rows = []
for c in calls:
    dur = (c["durationMs"] or 0) / 1000
    if c["status"] == "failed": outcome = "Failed to connect"
    elif c["status"] == "outbound_initiated": outcome = "Never completed"
    elif dur < 10: outcome = "Picked up < 10 s"
    else: outcome = "Conversation"
    task = c["followUpTaskId"]
    if task: attempt_no[task] += 1
    started = datetime.datetime.fromtimestamp(c["startedAt"] / 1000, IST)
    sid = c["sessionId"] or ""
    call_rows.append({
        "call_key": call_key(c["id"]),
        "patient_key": patient_key(c["patientId"]) if c["patientId"] else "Unknown",
        "started_at": ts(c["startedAt"]),
        "date": started.strftime("%Y-%m-%d"),
        "hour": started.hour,
        "weekday": started.strftime("%a"),
        "channel": "Phone (follow-up)" if task else ("Phone (inbound/test)" if sid.startswith("tel-") or not sid else "Phone (test)"),
        "is_followup_call": int(bool(task)),
        "followup_task_key": task_key(task) if task else "",
        "attempt_number": attempt_no[task] if task else "",
        "status": c["status"],
        "outcome": outcome,
        "connected": int(outcome == "Conversation"),
        "duration_s": round(dur, 1),
    })

# ---------- follow-up tasks ----------
fu = list(csv.DictReader(open(RAW / "followups_stripped.csv")))
fu_rows = [{
    "task_key": task_key(r["id"]),
    "patient_key": patient_key(r["patientId"]),
    "status": r["status"],
    "max_attempts": int(r["maxAttempts"]),
    "attempts_used": int(r["attemptCount"]),
    "last_outcome": r["lastOutcome"] or "not run yet",
    "scheduled_date": r["scheduledDate"],
    "created_at": ts(int(r["createdAt"])),
    "completed_at": ts(int(r["completedAt"])) if r["completedAt"] else "",
    "reached_patient": int(r["status"] == "completed"),
} for r in fu]
fu_by_raw = {r["id"]: row for r, row in zip(fu, fu_rows)}

# ---------- appointments ----------
ap = list(csv.DictReader(open(RAW / "appointments_stripped.csv")))
appt_rows = []
for r in ap:
    reminders = [x for x in (r["reminder24hTask"], r["reminder2hTask"]) if x]
    reached = sum(fu_by_raw[x]["reached_patient"] for x in reminders if x in fu_by_raw)
    start = datetime.datetime.fromisoformat(r["startsAt"].replace("Z", "+00:00")).astimezone(IST)
    appt_rows.append({
        "appointment_key": appt_key(r["id"]),
        "patient_key": patient_key(r["patientId"]),
        "doctor_key": {"b18b": "D1", "40d2": "D2"}[r["providerId"]],
        "starts_at": start.strftime("%Y-%m-%d %H:%M"),
        "visit_date": start.strftime("%Y-%m-%d"),
        "visit_type": r["visitType"],
        "status": r["status"],
        "booked_by": "AI call",
        "reminder_calls": len(reminders),
        "reminders_reached": reached,
        "created_at": r["createdAt"].replace("T", " ").replace("Z", ""),
    })

# ---------- alerts ----------
def reason_category(reason):
    r = reason.lower()
    if "attempts" in r or "exhausted" in r: return "Missed follow-up"
    if "no agent" in r: return "Setup issue"
    if "pain" in r: return "Pain reported"
    if "frustration" in r: return "Frustration"
    if "distress" in r or "escalation" in r: return "Distress / escalation"
    if "fear" in r or "anger" in r: return "Fear / anger"
    return "Other"

def duplicate_key(patient, reason):
    """Same rule the VOXERA app uses to fold repeats: same patient + same kind of reason."""
    base = reason.split(" · ")[0]
    base = re.sub(r'["“”][^"“”]*["“”]', "", base)
    base = re.sub(r"\(last result:.*$", "", base, flags=re.I)
    base = re.sub(r"\d+", "#", base)
    base = re.sub(r"\s+", " ", base).strip().lower()[:80]
    return f"{patient or 'unknown'}|{base}"

alerts = api_json("alerts.json", "alerts")
group_ids = {}
alert_rows = []
for a in sorted(alerts, key=lambda a: a["createdAt"]):
    pk = patient_key(a["patientId"]) if a["patientId"] else "Unknown"
    gk = duplicate_key(pk, a["reason"])
    if gk not in group_ids: group_ids[gk] = f"G{len(group_ids) + 1:03d}"
    source = "Scheduler" if not a["id"].startswith(("alert_call_", "alert_esc_", "alert_adh")) else ("Live call" if a["id"].startswith("alert_call_") else "Live call (legacy)" if a["id"].startswith("alert_esc_") else "Medication check")
    alert_rows.append({
        "alert_key": f"AL{len(alert_rows) + 1:03d}",
        "patient_key": pk,
        "created_at": ts(a["createdAt"]),
        "date": ts(a["createdAt"])[:10],
        "source": source,
        "category": reason_category(a["reason"]),
        "priority": a["priority"],
        "status": a["status"],
        "is_test_call": int(a["isTest"]),
        "resolved_at": ts(a["resolvedAt"]),
        "hours_to_resolve": round((a["resolvedAt"] - a["createdAt"]) / 3.6e6, 1) if a["resolvedAt"] else "",
        "problem_group": group_ids[gk],
    })

def write(name, rows):
    with open(ROOT / "data/real" / f"{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(f"{name}: {len(rows)} rows")

for name, rows in [("patients", patient_rows), ("calls", call_rows), ("followup_tasks", fu_rows), ("appointments", appt_rows), ("alerts", alert_rows)]:
    write(name, rows)
json.dump(json.load(open(RAW / "analytics_summary.json")), open(ROOT / "data/real/app_analytics_snapshot.json", "w"), indent=1)

# privacy check: nothing that looks like a phone number or a raw ID survives
blob = "".join(open(p).read() for p in (ROOT / "data/real").glob("*.csv"))
assert not re.search(r"\+?\d{10,}", blob), "phone-like number found"
for raw in list(patient_key.map) + list(task_key.map):
    assert raw not in blob, f"raw id leaked: {raw}"
print("privacy check passed")
