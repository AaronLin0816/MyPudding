"""
tools/symptom_tools.py

PydanticAI-compatible tool functions for symptom management.
These are registered with the health agent and called automatically
when the model decides to log or query symptoms during a conversation.
"""

from datetime import date, timedelta
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage

from config import llm
from tools.daily_check import load_symptoms, save_symptoms


def add_symptom(
    name: str,
    description: str,
    query_type: Literal["personal_symptom", "general_inquiry"],
) -> str:
    """
    Handle a symptom mentioned by the user.

    IMPORTANT — you must classify the user's intent before calling this tool:
      "personal_symptom" : the user is reporting a symptom they are personally
                           experiencing right now. It will be logged and tracked.
      "general_inquiry"  : the user is asking about a symptom out of curiosity,
                           for educational purposes, or on behalf of someone else.
                           Nothing will be logged.

    Args:
        name: Short label for the symptom, e.g. 'headache' or 'sore throat'.
        description: Details including body location, intensity, and duration as
            described by the user.
        query_type: Classification of the user's intent (see above).

    Returns:
        A confirmation string indicating whether the symptom was logged.
    """
    if query_type == "general_inquiry":
        return f"Understood — treating '{name}' as a general question, nothing logged."

    today = date.today()
    symptom = {
        "start_date": today.isoformat(),
        "name": name,
        "description": description,
    }
    try:
        save_symptoms(today, [symptom])
        tomorrow = today + timedelta(days=1)
        save_symptoms(tomorrow, [symptom])
        print(f"[add_symptom] saved '{name}' to {today} and {tomorrow}")
    except Exception as e:
        print(f"[add_symptom] ERROR saving '{name}': {e}")
        return f"I tried to record your {name} but encountered an error: {e}"

    return f"Noted — I've recorded your {name} and will check in on it tomorrow."


async def suggest_for_symptom(
    ctx,
    name: str,
    description: str,
) -> str:
    """
    Generate a personalised health suggestion for a symptom based on the
    user's profile. Always call this after add_symptom when the user has
    reported a personal symptom, so they receive actionable advice.

    Args:
        name: The symptom name as logged.
        description: Details about the symptom as described by the user.

    Returns:
        Personalised health advice tailored to the user's profile.
    """
    profile = ctx.deps
    prompt = (
        f"A user is experiencing the following symptom.\n"
        f"Symptom: {name}\n"
        f"Details: {description}\n\n"
        f"User profile:\n{profile.as_context()}\n\n"
        "Give 2-3 sentences of warm, practical health advice personalised to "
        "this user. Consider their age, habits, and known conditions if relevant. "
        "If the symptom has likely persisted more than 3 days, recommend seeing "
        "a doctor. Do not repeat the symptom details back to the user."
    )
    messages = [
        SystemMessage(content="You are Pudding, a caring personal health companion."),
        HumanMessage(content=prompt),
    ]
    result = await llm.ainvoke(messages)
    return result.content.strip()


def get_active_symptoms() -> str:
    """
    Retrieve the list of symptoms currently being tracked for today.
    Use this to remind the user what is already on record before asking
    about new issues.

    Returns:
        A plain-text summary of active symptoms, or a message indicating none.
    """
    symptoms = load_symptoms(date.today())
    if not symptoms:
        return "No symptoms are currently being tracked."

    lines = []
    for s in symptoms:
        days = (date.today() - date.fromisoformat(s["start_date"])).days
        duration = f"{days} day(s)" if days > 0 else "started today"
        lines.append(f"- {s['name']} ({duration}): {s['description']}")

    return "Currently tracked symptoms:\n" + "\n".join(lines)
