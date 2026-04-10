# agents/partner_agent.py
# Partner mode sub-agent.
#
# Activated when the user reports having a girlfriend.
# Responsibilities:
#   - Collect and update partner profile (name, birthday, cycle details).
#   - Track partner symptoms reported by the user; recommend and log until resolved.
#   - Surface proactive reminders (birthday, expected period, mid-cycle) via
#     reminder_tools so they appear during the user's daily check-in.
#
# Tools bound to this agent (imported from tools/):
#   partner_tools, symptom_tools, reminder_tools, storage_tools
