# tools/symptom_tools.py
# Tool functions for symptom lifecycle management.
#
# Functions (to be implemented):
#   add_symptom(owner, symptom, severity, notes)
#     -> Records a new symptom for "user" or "partner" in symptoms.json.
#
#   get_active_symptoms(owner)
#     -> Returns all unresolved symptoms for the given owner.
#
#   update_symptom(symptom_id, severity, notes)
#     -> Appends a follow-up entry to an existing symptom's history.
#
#   resolve_symptom(symptom_id)
#     -> Marks a symptom as resolved with today's date.
#
#   get_symptom_history(owner, days)
#     -> Returns the symptom log for the past N days.
