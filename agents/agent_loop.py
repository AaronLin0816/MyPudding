"""
agents/agent_loop.py

Direct Anthropic SDK agent loop for the chat turn.
Replaces PydanticAI to correctly handle mixed text+tool_use responses:
when stop_reason == "tool_use", all tool calls are executed before the
next model request, so files are always written and tools never skipped.
"""

import os
from anthropic import AsyncAnthropic
from models.user import UserProfile
from tools.symptom_tools import add_symptom, get_active_symptoms, suggest_for_symptom
from tools.partner_tools import (
    setup_partner, save_partner_cycle, get_partner_profile,
    add_partner_symptom, get_partner_active_symptoms,
)


class _Ctx:
    """Minimal stand-in for PydanticAI RunContext."""
    def __init__(self, profile: UserProfile):
        self.deps = profile


TOOLS = [
    {
        "name": "add_symptom",
        "description": (
            "Handle a symptom mentioned by the user. "
            "Use query_type='personal_symptom' when the user is reporting "
            "a symptom they personally have right now (it will be logged). "
            "Use query_type='general_inquiry' for educational questions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Short label, e.g. 'headache'"},
                "description": {"type": "string", "description": "Location, intensity, duration"},
                "query_type": {
                    "type": "string",
                    "enum": ["personal_symptom", "general_inquiry"],
                },
            },
            "required": ["name", "description", "query_type"],
        },
    },
    {
        "name": "get_active_symptoms",
        "description": "Retrieve the list of symptoms currently being tracked for the user.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "suggest_for_symptom",
        "description": "Generate personalised health advice for a symptom. Call after add_symptom for personal symptoms.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "description": {"type": "string"},
            },
            "required": ["name", "description"],
        },
    },
    {
        "name": "setup_partner",
        "description": "Save basic partner information and mark the user as having a partner.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "birthday": {"type": "string", "description": "YYYY-MM-DD"},
                "gender": {"type": "string", "enum": ["female", "male", "other"]},
            },
            "required": ["name", "birthday", "gender"],
        },
    },
    {
        "name": "save_partner_cycle",
        "description": "Save menstrual cycle details for a female partner.",
        "input_schema": {
            "type": "object",
            "properties": {
                "cycle_length_days": {"type": "integer"},
                "period_length_days": {"type": "integer"},
                "last_period_start": {"type": "string", "description": "YYYY-MM-DD"},
            },
            "required": ["cycle_length_days", "period_length_days", "last_period_start"],
        },
    },
    {
        "name": "get_partner_profile",
        "description": "Retrieve the current partner profile.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "add_partner_symptom",
        "description": "Record a symptom the user's partner is currently experiencing.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "description": {"type": "string"},
            },
            "required": ["name", "description"],
        },
    },
    {
        "name": "get_partner_active_symptoms",
        "description": "Retrieve the list of symptoms currently being tracked for the partner.",
        "input_schema": {"type": "object", "properties": {}},
    },
]


async def _call_tool(name: str, args: dict, profile: UserProfile) -> str:
    ctx = _Ctx(profile)
    if name == "add_symptom":
        return add_symptom(**args)
    if name == "get_active_symptoms":
        return get_active_symptoms()
    if name == "suggest_for_symptom":
        return await suggest_for_symptom(ctx, **args)
    if name == "setup_partner":
        return setup_partner(ctx, **args)
    if name == "save_partner_cycle":
        return save_partner_cycle(**args)
    if name == "get_partner_profile":
        return get_partner_profile()
    if name == "add_partner_symptom":
        return add_partner_symptom(**args)
    if name == "get_partner_active_symptoms":
        return get_partner_active_symptoms()
    return f"Unknown tool: {name}"


async def run_turn(
    user_input: str,
    history: list,
    profile: UserProfile,
    system_prompt: str,
) -> tuple[str, list, list[dict]]:
    """
    Run one agent turn.
    Returns (response_text, updated_history, tool_calls_log).

    History is a list of Anthropic-format message dicts.
    The Anthropic SDK sets stop_reason='tool_use' whenever tool calls are
    present, so we always execute every tool before the next model request —
    mixed text+tool responses are handled correctly.
    """
    client = AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    messages = list(history)
    messages.append({"role": "user", "content": user_input})
    tool_calls_log: list[dict] = []

    while True:
        response = await client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=2048,
            system=system_prompt,
            tools=TOOLS,
            messages=messages,
        )

        print(f"[agent_loop] stop_reason={response.stop_reason}, blocks={[b.type for b in response.content]}")
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "tool_use":
            print("It's a tool use!")
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    print(f"[agent_loop] executing tool: {block.name} args={block.input}")
                    result = await _call_tool(block.name, block.input, profile)
                    tool_calls_log.append({
                        "name": block.name,
                        "args": dict(block.input),
                        "result": str(result),
                    })
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result),
                    })
            messages.append({"role": "user", "content": tool_results})
        else:
            print("There is no tool use!")
            text = "".join(
                block.text for block in response.content if hasattr(block, "text")
            )
            return text, messages, tool_calls_log
