"""
agents/health_agent.py

PydanticAI-based health companion agent for the interactive Q&A loop.
Maintains message history across turns within a session.

Tools are imported from tools/ and registered at agent construction time.
To add a new tool: implement it in the appropriate tools/ file, import it
here, and add it to the TOOLS list.
"""

import os
from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.providers.anthropic import AnthropicProvider

from prompts.system import SYSTEM_PROMPT
from models.user import UserProfile
from tools.symptom_tools import add_symptom, get_active_symptoms, suggest_for_symptom
from tools.partner_tools import (
    setup_partner,
    save_partner_cycle,
    get_partner_profile,
    add_partner_symptom,
    get_partner_active_symptoms,
)

class HealthResponse(BaseModel):
    message: str


# ---------------------------------------------------------------------------
# Tool registry — add new tools here as the project grows
# ---------------------------------------------------------------------------

TOOLS = [
    # Symptom tools
    add_symptom,
    get_active_symptoms,
    suggest_for_symptom,
    # Partner tools
    setup_partner,
    save_partner_cycle,
    get_partner_profile,
    add_partner_symptom,
    get_partner_active_symptoms,
]


def build_agent(user_context: str) -> Agent:
    """
    Create a PydanticAI Agent for the chat loop.
    user_context: the formatted profile string injected into the system prompt.
    """
    model = AnthropicModel(
        "claude-haiku-4-5-20251001",
        provider=AnthropicProvider(api_key=os.environ.get("ANTHROPIC_API_KEY")),
    )

    full_system_prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"## Current user profile\n{user_context}"
    )

    return Agent(model=model, system_prompt=full_system_prompt, tools=TOOLS, deps_type=UserProfile, output_type=HealthResponse)
