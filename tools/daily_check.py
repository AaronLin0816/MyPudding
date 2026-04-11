"""
tools/daily_check.py

Daily symptom check-in tool.

Date-file schema  (data/dates/YYYY-MM-DD.json):
{
  "date": "2026-04-11",
  "symptoms": [
    {
      "start_date":   "2026-04-09",
      "name":         "headache",
      "description":  "mild throbbing headache on the right side"
    }
  ]
}

Flow:
  1. Load today's date file (empty list if file does not exist).
  2. For each symptom, ask a model-generated follow-up question.
  3. Classify the user's reply as resolved / ongoing via the model.
  4. Resolved  → tell the user, drop the symptom.
     Ongoing   → give brief advice, carry the symptom to tomorrow's file
                 keeping the original start_date.
"""

import json
import os
from datetime import date, timedelta
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from config import llm


# ---------------------------------------------------------------------------
# Structured output schema for symptom resolution judgement
# ---------------------------------------------------------------------------

class SymptomStatus(BaseModel):
    """Structured judgement on whether a symptom has resolved."""
    status: Literal["resolved", "ongoing"] = Field(
        description=(
            "'resolved' if the user indicates the symptom is gone or clearly better, "
            "'ongoing' if it persists, is unchanged, or the reply is ambiguous."
        )
    )
    reason: str = Field(
        description="One short sentence explaining why this status was chosen."
    )


_resolution_checker = llm.with_structured_output(SymptomStatus)

DATES_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "dates")


# ---------------------------------------------------------------------------
# File helpers
# ---------------------------------------------------------------------------

def _filepath(target_date: date) -> str:
    return os.path.join(DATES_DIR, f"{target_date.isoformat()}.json")


def load_symptoms(target_date: date) -> list[dict]:
    """Return the symptom list for the given date, or [] if the file is absent."""
    path = _filepath(target_date)
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f).get("symptoms", [])


def save_symptoms(target_date: date, symptoms: list[dict]) -> None:
    """
    Write symptoms to a date file.
    If the file already exists, merge — avoiding duplicate (name, start_date) pairs.
    """
    os.makedirs(DATES_DIR, exist_ok=True)
    path = _filepath(target_date)

    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"date": target_date.isoformat(), "symptoms": []}

    existing_keys = {(s["name"], s["start_date"]) for s in data["symptoms"]}
    for symptom in symptoms:
        if (symptom["name"], symptom["start_date"]) not in existing_keys:
            data["symptoms"].append(symptom)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# LLM helpers
# ---------------------------------------------------------------------------

def _generate_followup(symptom: dict) -> str:
    """Generate a short, caring follow-up question for the symptom."""
    days = (date.today() - date.fromisoformat(symptom["start_date"])).days
    duration_text = f"{days} day(s) ago" if days > 0 else "today"
    prompt = (
        f"You are following up on a user's symptom that started {duration_text}.\n"
        f"Symptom: {symptom['name']}\n"
        f"Description: {symptom['description']}\n"
        "Ask one short, warm question to check whether this symptom is still "
        "present. Do not give advice yet. One sentence only."
    )
    messages = [SystemMessage(content="You are Pudding, a caring health companion."),
                HumanMessage(content=prompt)]
    return llm.invoke(messages).content.strip()


def _is_resolved(symptom_name: str, user_reply: str) -> bool:
    """Return True if the user's reply indicates the symptom has resolved."""
    prompt = (
        f"The user was asked whether their '{symptom_name}' is still bothering them.\n"
        f"Their reply: \"{user_reply}\"\n"
        "Classify the reply as 'resolved' or 'ongoing'."
    )
    result: SymptomStatus = _resolution_checker.invoke([HumanMessage(content=prompt)])
    return result.status == "resolved"


def _generate_advice(symptom: dict) -> str:
    """Generate brief health advice for a symptom that is still ongoing."""
    days = (date.today() - date.fromisoformat(symptom["start_date"])).days
    prompt = (
        f"Symptom: {symptom['name']}\n"
        f"Description: {symptom['description']}\n"
        f"Duration: {days} day(s)\n"
        "Give 2-3 sentences of warm, practical health advice. "
        "If it has lasted more than 3 days, recommend consulting a doctor."
    )
    messages = [SystemMessage(content="You are Pudding, a caring health companion."),
                HumanMessage(content=prompt)]
    return llm.invoke(messages).content.strip()


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_daily_check() -> None:
    """
    Run the daily symptom check-in for today.
    Ongoing symptoms are automatically carried forward to tomorrow's date file.
    """
    today = date.today()
    symptoms = load_symptoms(today)

    if not symptoms:
        return

    print("Pudding: Before we get started, let me check in on how you've been feeling.\n")

    ongoing = []
    for symptom in symptoms:
        question = _generate_followup(symptom)
        print(f"Pudding: {question}")
        user_reply = input("You: ").strip()

        if _is_resolved(symptom["name"], user_reply):
            print(f"\nPudding: Really glad to hear your {symptom['name']} has improved! "
                  "I'll stop tracking that one.\n")
        else:
            advice = _generate_advice(symptom)
            print(f"\nPudding: {advice}\n")
            ongoing.append(symptom)

    if ongoing:
        tomorrow = today + timedelta(days=1)
        save_symptoms(tomorrow, ongoing)
        names = ", ".join(s["name"] for s in ongoing)
        print(f"Pudding: I've noted {names} to follow up on tomorrow.\n")
