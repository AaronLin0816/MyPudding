# agents/health_agent.py
# Core health companion agent.
#
# Owns the main conversation loop and tool registry.
# Capabilities:
#   - Daily check-in: detect new discomfort, follow up on each symptom,
#     and surface health recommendations when discomfort persists.
#   - On-demand Q&A: answer user health questions at any time.
#   - Delegate to partner_agent when the user switches to partner mode.
#
# Tools bound to this agent (imported from tools/):
#   symptom_tools, reminder_tools, storage_tools
