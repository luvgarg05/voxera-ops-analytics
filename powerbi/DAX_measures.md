# DAX measures

Create these in Power BI (Modeling → New measure). Table names match the CSVs in `data/powerbi/`.

```DAX
Total Calls = COUNTROWS ( fact_calls )

Connected Calls = SUM ( fact_calls[connected] )

Connect Rate % = DIVIDE ( [Connected Calls], [Total Calls] )

First Attempt Connect % =
CALCULATE ( [Connect Rate %], fact_calls[attempt_number] = 1, fact_calls[is_followup_call] = 1 )

Retry Connect % =
CALCULATE ( [Connect Rate %], fact_calls[attempt_number] > 1, fact_calls[is_followup_call] = 1 )

Open Alerts = CALCULATE ( COUNTROWS ( fact_alerts ), fact_alerts[status] = "open" )

Distinct Problems =
CALCULATE ( DISTINCTCOUNT ( fact_alerts[problem_group] ), fact_alerts[status] = "open" )

Alert Repeat % = DIVIDE ( [Open Alerts] - [Distinct Problems], [Open Alerts] )

Follow-ups Scheduled = COUNTROWS ( fact_followups )

Follow-ups Reached = SUM ( fact_followups[reached_patient] )

Follow-up Reach % = DIVIDE ( [Follow-ups Reached], [Follow-ups Scheduled] )

Bookings = COUNTROWS ( fact_appointments )

Duplicate Bookings = SUM ( fact_appointments[is_duplicate] )

Duplicate Booking % = DIVIDE ( [Duplicate Bookings], [Bookings] )

Reminder Reach % = DIVIDE ( SUM ( fact_appointments[reminder_reached] ), [Bookings] )
```

Format every `%` measure as Percentage (Measure tools → Format → Percentage, 0 decimals).
