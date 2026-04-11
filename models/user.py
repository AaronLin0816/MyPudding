import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List

USER_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "user.json")

# Fields that must be filled before the agent can start the main loop.
REQUIRED_FIELDS = ["name", "birthday", "gender"]

# Human-readable prompts used during onboarding for each required field.
FIELD_PROMPTS = {
    "name":     "What's your name?",
    "birthday": "What's your birthday? (YYYY-MM-DD)",
    "gender":   "What's your gender?",
}


@dataclass
class Habits:
    sleep_schedule:     str  = ""
    exercise_frequency: str  = ""
    diet:               str  = ""
    smoking:            bool = False
    alcohol:            bool = False


@dataclass
class UserProfile:
    name:             str        = ""
    birthday:         str        = ""
    gender:           str        = ""
    hobbies:          List[str]  = field(default_factory=list)
    habits:           Habits     = field(default_factory=Habits)
    known_conditions: List[str]  = field(default_factory=list)
    allergies:        List[str]  = field(default_factory=list)
    has_partner:      bool       = False
    created_at:       str        = ""

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    @classmethod
    def load(cls) -> "UserProfile":
        """Load profile from user.json, returning defaults for missing keys."""
        try:
            with open(USER_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            data = {}

        habits_data = data.pop("habits", {})
        profile = cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        profile.habits = Habits(**{k: v for k, v in habits_data.items() if k in Habits.__dataclass_fields__})
        return profile

    def save(self) -> None:
        """Persist the current profile to user.json."""
        data = asdict(self)
        if not data["created_at"]:
            data["created_at"] = datetime.now().isoformat()
        with open(USER_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def missing_fields(self) -> List[str]:
        """Return the list of required fields that are still empty."""
        return [f for f in REQUIRED_FIELDS if not getattr(self, f)]

    def as_context(self) -> str:
        """
        Format the profile as a plain-text summary to inject into the LLM
        context so the model knows who it is talking to.
        """
        lines = [
            f"User name: {self.name or 'unknown'}",
            f"Birthday: {self.birthday or 'unknown'}",
            f"Gender: {self.gender or 'unknown'}",
        ]
        if self.hobbies:
            lines.append(f"Hobbies: {', '.join(self.hobbies)}")
        h = self.habits
        if h.sleep_schedule:
            lines.append(f"Sleep schedule: {h.sleep_schedule}")
        if h.exercise_frequency:
            lines.append(f"Exercise frequency: {h.exercise_frequency}")
        if h.diet:
            lines.append(f"Diet: {h.diet}")
        if h.smoking:
            lines.append("Smokes: yes")
        if h.alcohol:
            lines.append("Drinks alcohol: yes")
        if self.known_conditions:
            lines.append(f"Known conditions: {', '.join(self.known_conditions)}")
        if self.allergies:
            lines.append(f"Allergies: {', '.join(self.allergies)}")
        lines.append(f"Has partner: {'yes' if self.has_partner else 'no'}")
        return "\n".join(lines)
