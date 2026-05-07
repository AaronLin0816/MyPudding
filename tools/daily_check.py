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

from config import llm, stream_llm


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

DATES_DIR         = os.path.join(os.path.dirname(__file__), "..", "data", "dates")
DATES_PARTNER_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "dates_partner")


# ---------------------------------------------------------------------------
# File helpers
# ---------------------------------------------------------------------------

def _filepath(target_date: date, dates_dir: str = DATES_DIR) -> str:
    return os.path.join(dates_dir, f"{target_date.isoformat()}.json")


def load_symptoms(target_date: date, dates_dir: str = DATES_DIR) -> list[dict]:
    """Return the symptom list for the given date, or [] if the file is absent."""
    path = _filepath(target_date, dates_dir)
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f).get("symptoms", [])


def save_symptoms(target_date: date, symptoms: list[dict], dates_dir: str = DATES_DIR) -> None:
    """
    Write symptoms to a date file.
    If the file already exists, merge — avoiding duplicate (name, start_date) pairs.
    """
    os.makedirs(dates_dir, exist_ok=True)
    path = _filepath(target_date, dates_dir)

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

def _stream_followup(symptom: dict) -> None:
    """Stream a follow-up question for the symptom directly to stdout."""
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
    stream_llm(messages)


def _is_resolved(symptom_name: str, user_reply: str) -> bool:
    """Return True if the user's reply indicates the symptom has resolved."""
    prompt = (
        f"The user was asked whether their '{symptom_name}' is still bothering them.\n"
        f"Their reply: \"{user_reply}\"\n"
        "Classify the reply as 'resolved' or 'ongoing'."
    )
    result: SymptomStatus = _resolution_checker.invoke([HumanMessage(content=prompt)])
    return result.status == "resolved"


def _stream_advice(symptom: dict) -> None:
    """Stream health advice for an ongoing symptom directly to stdout."""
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
    stream_llm(messages)


# ---------------------------------------------------------------------------
# Partner check and tips
# ---------------------------------------------------------------------------

def _stream_partner_followup(symptom: dict) -> None:
    """Stream a follow-up question about a partner's symptom directly to stdout."""
    days = (date.today() - date.fromisoformat(symptom["start_date"])).days
    duration_text = f"{days} day(s) ago" if days > 0 else "today"
    prompt = (
        f"You are following up on the user's partner's symptom that started {duration_text}.\n"
        f"Symptom: {symptom['name']}\n"
        f"Description: {symptom['description']}\n"
        "Ask the user one short, warm question to check whether their partner's "
        "symptom is still present. Address the user directly. One sentence only."
    )
    messages = [SystemMessage(content="You are Pudding, a caring health companion."),
                HumanMessage(content=prompt)]
    stream_llm(messages)


def _stream_partner_tip(symptom: dict) -> None:
    """Stream a partner tip directly to stdout."""
    days = (date.today() - date.fromisoformat(symptom["start_date"])).days
    prompt = (
        f"The user's partner has the following symptom that started {days} day(s) ago.\n"
        f"Symptom: {symptom['name']}\n"
        f"Description: {symptom['description']}\n"
        "Give 2-3 sentences of warm, practical advice the user can share with "
        "their partner. Address the user directly (e.g. 'You could remind her…'). "
        "If the symptom has lasted more than 3 days suggest seeing a doctor."
    )
    messages = [SystemMessage(content="You are Pudding, a caring health companion."),
                HumanMessage(content=prompt)]
    stream_llm(messages)


def _run_partner_check(today: date) -> list[dict]:
    """
    Interactive check-in for each of the partner's tracked symptoms.
    Asks the user whether each symptom has resolved; carries ongoing ones
    to tomorrow's partner date file.
    Returns the list of still-ongoing symptoms.
    """
    symptoms = load_symptoms(today, dates_dir=DATES_PARTNER_DIR)
    if not symptoms:
        return []

    print("Pudding: Now let me check in on your partner as well.\n")

    ongoing = []
    for symptom in symptoms:
        print("Pudding: ", end="", flush=True)
        _stream_partner_followup(symptom)
        user_reply = input("You: ").strip()

        if _is_resolved(symptom["name"], user_reply):
            print(f"\nPudding: Glad to hear your partner's {symptom['name']} has improved! "
                  "I'll stop tracking that one.\n")
        else:
            ongoing.append(symptom)

    if ongoing:
        save_symptoms(today + timedelta(days=1), ongoing, dates_dir=DATES_PARTNER_DIR)
        names = ", ".join(s["name"] for s in ongoing)
        print(f"Pudding: I've noted {names} to follow up on for your partner tomorrow.\n")

    return ongoing


def _give_partner_tips(symptoms: list[dict]) -> None:
    """Stream a helpful tip for each ongoing partner symptom."""
    if not symptoms:
        return

    names = ", ".join(s["name"] for s in symptoms)
    print(f"Pudding: Here are a few things you can do to help your partner with {names}:\n")

    for symptom in symptoms:
        print(f"  • {symptom['name'].capitalize()}: ", end="", flush=True)
        _stream_partner_tip(symptom)
        print()


# ---------------------------------------------------------------------------
# Async helpers for web UI (return text instead of printing)
# ---------------------------------------------------------------------------

async def generate_followup_text(symptom: dict, kind: str = "user") -> str:
    days = (date.today() - date.fromisoformat(symptom["start_date"])).days
    duration_text = f"{days} day(s) ago" if days > 0 else "today"
    if kind == "partner":
        prompt = (
            f"You are following up on the user's partner's symptom that started {duration_text}.\n"
            f"Symptom: {symptom['name']}\n"
            f"Description: {symptom['description']}\n"
            "Ask the user one short, warm question to check whether their partner's "
            "symptom is still present. Address the user directly. One sentence only."
        )
    else:
        prompt = (
            f"You are following up on a user's symptom that started {duration_text}.\n"
            f"Symptom: {symptom['name']}\n"
            f"Description: {symptom['description']}\n"
            "Ask one short, warm question to check whether this symptom is still "
            "present. Do not give advice yet. One sentence only."
        )
    messages = [SystemMessage(content="You are Pudding, a caring health companion."),
                HumanMessage(content=prompt)]
    result = await llm.ainvoke(messages)
    return result.content


async def generate_advice_text(symptom: dict) -> str:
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
    result = await llm.ainvoke(messages)
    return result.content


async def generate_partner_tip_text(symptom: dict) -> str:
    days = (date.today() - date.fromisoformat(symptom["start_date"])).days
    prompt = (
        f"The user's partner has the following symptom that started {days} day(s) ago.\n"
        f"Symptom: {symptom['name']}\n"
        f"Description: {symptom['description']}\n"
        "Give 2-3 sentences of warm, practical advice the user can share with "
        "their partner. Address the user directly. "
        "If the symptom has lasted more than 3 days suggest seeing a doctor."
    )
    messages = [SystemMessage(content="You are Pudding, a caring health companion."),
                HumanMessage(content=prompt)]
    result = await llm.ainvoke(messages)
    return result.content


async def is_resolved_async(symptom_name: str, user_reply: str) -> bool:
    prompt = (
        f"The user was asked whether their '{symptom_name}' is still bothering them.\n"
        f"Their reply: \"{user_reply}\"\n"
        "Classify the reply as 'resolved' or 'ongoing'."
    )
    result: SymptomStatus = await _resolution_checker.ainvoke([HumanMessage(content=prompt)])
    return result.status == "resolved"


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_daily_check() -> None:
    """
    Run the daily check-in for today.
    Order: user symptoms → partner symptom check → partner tips.
    Ongoing symptoms (user and partner) are carried to tomorrow's date files.
    All LLM responses are streamed token-by-token.
    """
    today = date.today()

    # --- User symptoms ---
    symptoms = load_symptoms(today)
    if symptoms:
        print("Pudding: Before we get started, let me check in on how you've been feeling.\n")

        ongoing = []
        for symptom in symptoms:
            print("Pudding: ", end="", flush=True)
            _stream_followup(symptom)
            user_reply = input("You: ").strip()

            if _is_resolved(symptom["name"], user_reply):
                print(f"\nPudding: Really glad to hear your {symptom['name']} has improved! "
                      "I'll stop tracking that one.\n")
            else:
                print("\nPudding: ", end="", flush=True)
                _stream_advice(symptom)
                print()
                ongoing.append(symptom)

        if ongoing:
            save_symptoms(today + timedelta(days=1), ongoing)
            names = ", ".join(s["name"] for s in ongoing)
            print(f"Pudding: I've noted {names} to follow up on tomorrow.\n")

    # --- Partner symptoms: check first, then tips ---
    ongoing_partner = _run_partner_check(today)
    _give_partner_tips(ongoing_partner)
