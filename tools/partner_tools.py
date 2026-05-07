"""
tools/partner_tools.py

PydanticAI-compatible tool functions for partner profile management
and partner symptom tracking.

Setup flow the agent should follow when a user mentions having a partner:
  1. Call setup_partner() with basic info (name, birthday, gender).
  2. If gender is "female", call save_partner_cycle() to collect cycle details.
  3. Optionally call get_partner_profile() at any time to review stored info.

Partner symptoms are stored in data/dates_partner/YYYY-MM-DD.json,
using the exact same schema as data/dates/.
"""

import json
import os
from datetime import date, timedelta
from typing import Literal

from tools.daily_check import DATES_PARTNER_DIR, load_symptoms, save_symptoms

PARTNER_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "partner.json")
USER_FILE    = os.path.join(os.path.dirname(__file__), "..", "data", "user.json")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_partner() -> dict:
    try:
        with open(PARTNER_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_partner(data: dict) -> None:
    try:
        with open(PARTNER_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"[partner] saved partner.json: {list(data.keys())}")
    except Exception as e:
        print(f"[partner] ERROR writing partner.json: {e}")
        raise


def _set_has_partner(flag: bool) -> None:
    """Flip has_partner in user.json."""
    try:
        with open(USER_FILE, "r", encoding="utf-8") as f:
            user = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        user = {}
    user["has_partner"] = flag
    try:
        with open(USER_FILE, "w", encoding="utf-8") as f:
            json.dump(user, f, indent=2, ensure_ascii=False)
        print(f"[partner] updated user.json has_partner={flag}")
    except Exception as e:
        print(f"[partner] ERROR writing user.json: {e}")
        raise


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

def setup_partner(
    ctx,
    name: str,
    birthday: str,
    gender: Literal["female", "male", "other"],
) -> str:
    """
    Save basic partner information and mark the user as having a partner.
    Call this as soon as the user confirms they have a partner and you have
    collected the three required fields.

    After calling this tool:
      - If gender is 'female', you MUST follow up with save_partner_cycle()
        to collect menstrual cycle details.
      - For other genders, setup is complete.

    Args:
        name:     Partner's first name.
        birthday: Partner's birthday in YYYY-MM-DD format.
        gender:   Partner's gender — 'female', 'male', or 'other'.

    Returns:
        Confirmation and the next required action (if any).
    """
    try:
        data = _load_partner()
        data["name"]     = name
        data["birthday"] = birthday
        data["gender"]   = gender
        _save_partner(data)
        ctx.deps.has_partner = True
        _set_has_partner(True)
    except Exception as e:
        return f"Error saving partner profile: {e}"

    if gender == "female":
        return (
            f"Saved {name}'s basic profile. "
            "Because she is female, please now call save_partner_cycle() "
            "to record her menstrual cycle details."
        )
    return f"Saved {name}'s profile. Partner setup is complete."


def save_partner_cycle(
    cycle_length_days: int,
    period_length_days: int,
    last_period_start: str,
) -> str:
    """
    Save menstrual cycle details for a female partner.
    Only call this after setup_partner() has been called with gender='female'.

    Args:
        cycle_length_days:  Average number of days between period start dates
                            (typically 21–35).
        period_length_days: Average number of days the period lasts (typically 3–7).
        last_period_start:  Date the most recent period started, in YYYY-MM-DD format.

    Returns:
        Confirmation that cycle details have been saved.
    """
    try:
        data = _load_partner()
        data["cycle_length_days"]  = cycle_length_days
        data["period_length_days"] = period_length_days
        data["last_period_start"]  = last_period_start
        _save_partner(data)
    except Exception as e:
        return f"Error saving cycle details: {e}"

    return (
        f"Cycle details saved — {cycle_length_days}-day cycle, "
        f"{period_length_days}-day period, last started {last_period_start}. "
        "I'll remind you before her next expected period."
    )


def get_partner_profile() -> str:
    """
    Retrieve the current partner profile.
    Use this to check what information is already on file before asking
    the user to repeat details, or to answer questions about the partner.

    Returns:
        A plain-text summary of the stored partner profile, or a message
        indicating no partner has been set up yet.
    """
    data = _load_partner()
    if not data.get("name"):
        return "No partner profile has been set up yet."

    lines = [
        f"Name:     {data.get('name', '—')}",
        f"Birthday: {data.get('birthday', '—')}",
        f"Gender:   {data.get('gender', '—')}",
    ]
    if data.get("gender") == "female":
        lines += [
            f"Cycle length:  {data.get('cycle_length_days', '—')} days",
            f"Period length: {data.get('period_length_days', '—')} days",
            f"Last period:   {data.get('last_period_start', '—')}",
        ]
    if data.get("special_dates"):
        lines.append("Special dates: " + ", ".join(
            f"{d['label']} ({d['date']})" for d in data["special_dates"]
        ))
    return "\n".join(lines)


def add_partner_symptom(name: str, description: str) -> str:
    """
    Record a symptom the user's partner is currently experiencing.
    Saves it only to tomorrow's partner date file so it is picked up at
    the next daily check-in and tracked until resolved.

    Call this whenever the user reports that their partner has a symptom.
    Only call this when the partner is personally experiencing the symptom
    right now — not for general questions about symptoms.

    Args:
        name:        Short label for the symptom, e.g. 'cramps' or 'fever'.
        description: Details including location, intensity, and duration as
                     described by the user.

    Returns:
        Confirmation that the symptom has been logged for tomorrow's check-in.
    """
    symptom = {
        "start_date": date.today().isoformat(),
        "name": name,
        "description": description,
    }
    try:
        tomorrow = date.today() + timedelta(days=1)
        save_symptoms(tomorrow, [symptom], dates_dir=DATES_PARTNER_DIR)
        print(f"[partner] saved symptom '{name}' to dates_partner/{tomorrow}")
    except Exception as e:
        print(f"[partner] ERROR saving partner symptom: {e}")
        return f"Error recording partner symptom: {e}"
    return f"Noted — I've recorded your partner's {name} and will bring it up tomorrow."


def get_partner_active_symptoms() -> str:
    """
    Retrieve the list of symptoms currently being tracked for the partner.
    Use this before asking about new partner symptoms to avoid duplicates,
    or to give the user an overview of their partner's tracked conditions.

    Returns:
        A plain-text summary of the partner's active symptoms, or a message
        indicating none are currently tracked.
    """
    symptoms = load_symptoms(date.today(), dates_dir=DATES_PARTNER_DIR)
    if not symptoms:
        return "No partner symptoms are currently being tracked."

    lines = []
    for s in symptoms:
        days = (date.today() - date.fromisoformat(s["start_date"])).days
        duration = f"{days} day(s)" if days > 0 else "started today"
        lines.append(f"- {s['name']} ({duration}): {s['description']}")

    return "Partner's tracked symptoms:\n" + "\n".join(lines)
