-- VOXERA Operations Analytics: business questions answered in SQL (SQLite)
-- real_* tables = anonymised live data; sim_* tables = SIMULATED month (Jan 2027)

-- Q1. Alert noise: how many open alerts are repeats of a problem already flagged?
SELECT COUNT(*)                                   AS open_alerts,
       COUNT(DISTINCT problem_group)              AS distinct_problems,
       ROUND(100.0 * (COUNT(*) - COUNT(DISTINCT problem_group)) / COUNT(*), 1) AS pct_repeats
FROM real_alerts
WHERE status = 'open' AND is_test_call = 0;

-- Q2. Do retries work? Connection rate by attempt number (follow-up calls only)
SELECT attempt_number,
       COUNT(*)                                   AS calls,
       SUM(connected)                             AS conversations,
       ROUND(100.0 * AVG(connected), 1)           AS connect_rate_pct
FROM real_calls
WHERE is_followup_call = 1
GROUP BY attempt_number
ORDER BY attempt_number;

-- Q3. Best time to call: connection rate by hour (hours with at least 5 calls)
SELECT hour, COUNT(*) AS calls, ROUND(100.0 * AVG(connected), 1) AS connect_rate_pct
FROM real_calls
GROUP BY hour
HAVING COUNT(*) >= 5
ORDER BY connect_rate_pct DESC;

-- Q4. Follow-up outcomes: how many scheduled follow-ups actually reached the patient?
SELECT status, last_outcome, COUNT(*) AS tasks
FROM real_followup_tasks
GROUP BY status, last_outcome
ORDER BY tasks DESC;

-- Q4b. Overdue backlog: follow-ups still "scheduled" after their date has passed
SELECT COUNT(*) AS overdue_tasks, MIN(scheduled_date) AS oldest_due
FROM real_followup_tasks
WHERE status = 'scheduled' AND scheduled_date < DATE('2026-12-07');

-- Q5. Appointment reminders: did the reminder calls reach anyone?
SELECT COUNT(*)                AS ai_booked_appointments,
       SUM(reminder_calls)     AS reminder_calls_planned,
       SUM(reminders_reached)  AS reminders_that_reached_patient
FROM real_appointments;

-- Q6. Duplicate bookings: same patient, same day, more than one AI-booked slot
WITH per_day AS (
  SELECT patient_key, visit_date, COUNT(*) AS slots
  FROM real_appointments
  GROUP BY patient_key, visit_date
)
SELECT SUM(slots)                                  AS slots_in_duplicate_days,
       SUM(slots - 1)                              AS extra_slots_blocked,
       ROUND(100.0 * SUM(slots - 1) / (SELECT COUNT(*) FROM real_appointments), 1) AS pct_of_all_bookings
FROM per_day
WHERE slots > 1;

-- Q7. What are open alerts about? (real calls only)
SELECT category, COUNT(*) AS open_alerts, COUNT(DISTINCT problem_group) AS distinct_problems
FROM real_alerts
WHERE status = 'open' AND is_test_call = 0
GROUP BY category
ORDER BY open_alerts DESC;

-- Q8. How long do resolved alerts wait? (hours from raised to resolved)
SELECT COUNT(*) AS resolved_alerts,
       ROUND(AVG(hours_to_resolve), 1) AS avg_hours,
       MIN(hours_to_resolve) AS fastest_hours,
       MAX(hours_to_resolve) AS slowest_hours
FROM real_alerts
WHERE status = 'resolved';

-- Q9 (SIMULATED month). Patients reached in fewer than half of their follow-ups
SELECT COUNT(*) AS patients,
       SUM(CASE WHEN reach_rate < 0.5 THEN 1 ELSE 0 END) AS reached_under_half,
       ROUND(100.0 * SUM(CASE WHEN reach_rate < 0.5 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct
FROM (
  SELECT patient_key, AVG(reached_patient) AS reach_rate
  FROM sim_followup_tasks
  GROUP BY patient_key
);

-- Q10 (SIMULATED month). Alert queue size with and without folding repeats
SELECT category,
       COUNT(*)                      AS alerts_raised,
       COUNT(DISTINCT problem_group) AS distinct_problems,
       ROUND(100.0 * (COUNT(*) - COUNT(DISTINCT problem_group)) / COUNT(*), 1) AS pct_repeats
FROM sim_alerts
GROUP BY category
ORDER BY alerts_raised DESC;
