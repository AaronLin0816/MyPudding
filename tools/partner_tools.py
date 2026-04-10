# tools/partner_tools.py
# Tool functions for managing partner profile and menstrual cycle data.
#
# Functions (to be implemented):
#   set_partner_profile(name, birthday, cycle_length, period_length, last_period_start)
#     -> Creates or overwrites the partner profile in partner.json.
#
#   get_partner_profile()
#     -> Returns the current partner profile dict.
#
#   update_last_period(start_date)
#     -> Records the most recent period start date and recomputes next expected dates.
#
#   get_cycle_status()
#     -> Returns current cycle phase, days until next period, and any upcoming reminders.
