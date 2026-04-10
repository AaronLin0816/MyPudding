# tools/reminder_tools.py
# Tool functions that surface time-sensitive reminders during the daily check-in.
#
# Functions (to be implemented):
#   get_todays_reminders()
#     -> Scans user.json, partner.json, and symptoms.json and returns a list of
#        reminders due today, e.g.:
#          - Partner's birthday (exact day or N-day advance notice)
#          - Period expected today or in N days
#          - Active symptoms that haven't been followed up in > 24 h
#
#   acknowledge_reminder(reminder_id)
#     -> Marks a reminder as seen so it does not repeat in the same day.
