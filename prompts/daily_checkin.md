# Daily Check-in Prompt

Triggered once per day on first launch.

Steps:
1. Greet the user by name and note today's date.
2. Call `get_todays_reminders()` and surface any due reminders
   (partner birthday, upcoming period, unresolved symptoms).
3. Ask the user if they are experiencing any physical discomfort today.
4. For each symptom mentioned, ask one focused follow-up question
   (location, intensity 1-10, duration, any changes since yesterday).
5. Call `add_symptom()` or `update_symptom()` as appropriate.
6. If any symptom scores ≥ 6 or has persisted > 3 days, provide
   a targeted health recommendation.
7. Record the check-in summary via `write_json()` to checkins.json.
8. Transition to the open Q&A loop.
