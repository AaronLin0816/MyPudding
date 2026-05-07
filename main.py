# main.py
# Entry point for MyPudding — the lifelong health companion agent.

import asyncio
from datetime import date
from langchain_core.messages import HumanMessage, SystemMessage

from config import stream_llm
from prompts.system import SYSTEM_PROMPT
from models.user import UserProfile, FIELD_PROMPTS
from tools.daily_check import run_daily_check
from agents.health_agent import build_agent


# ---------------------------------------------------------------------------
# Onboarding: collect any missing required fields
# ---------------------------------------------------------------------------

def onboard(profile: UserProfile) -> UserProfile:
    """Ask for each required field that is still empty and save the result."""
    missing = profile.missing_fields()
    if not missing:
        return profile

    print("Pudding: Before we start, I'd love to know a little about you!\n")
    for field_name in missing:
        answer = input(f"Pudding: {FIELD_PROMPTS[field_name]}\nYou: ").strip()
        setattr(profile, field_name, answer)

    profile.save()
    print()
    return profile


# ---------------------------------------------------------------------------
# Model-generated welcome (handles first-time onboarding internally)
# ---------------------------------------------------------------------------

def generate_welcome(profile: UserProfile) -> UserProfile:
    """
    If the profile has no name, run onboarding first then stream a first-time
    welcome. Otherwise stream a returning-user welcome.
    Returns the (possibly updated) profile.
    """
    today = date.today().strftime("%A, %B %d, %Y")

    if not profile.name:
        profile = onboard(profile)
        prompt = (
            f"Today is {today}. "
            f"The user has just set up their profile for the first time. "
            f"Here is their profile:\n{profile.as_context()}\n"
            "Welcome them warmly by name, introduce yourself as Pudding their "
            "personal health companion, mention today's date, and invite them to "
            "share how they are feeling. Keep it to one short paragraph."
        )
    else:
        prompt = (
            f"Today is {today}. "
            f"Here is the returning user's profile:\n{profile.as_context()}\n"
            "Greet them warmly by name in one short paragraph. Mention today's "
            "date naturally, wish them well, and invite them to share how they "
            "are feeling. Do not list the profile fields back to them."
        )

    messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)]
    print("Pudding: ", end="", flush=True)
    stream_llm(messages)
    print()
    return profile


# ---------------------------------------------------------------------------
# Async chat loop with streaming
# ---------------------------------------------------------------------------

async def chat_loop(agent, profile: UserProfile) -> None:
    history = []
    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("quit", "exit"):
            print("Pudding: Take care! See you tomorrow.")
            break
        if not user_input:
            continue

        print("\nPudding: ", end="", flush=True)
        buffer = ""
        async with agent.run_stream(user_input, message_history=history, deps=profile) as stream:
            async for chunk in stream.stream_text(delta=True):
                buffer += chunk
                while True:
                    space_idx = next(
                        (i for i, c in enumerate(buffer) if c in " \n\t"), -1
                    )
                    if space_idx == -1:
                        break
                    print(buffer[: space_idx + 1], end="", flush=True)
                    buffer = buffer[space_idx + 1 :]
            if buffer:
                print(buffer, end="", flush=True)
        print("\n")
        history = stream.all_messages()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run():
    profile = UserProfile.load()
    profile = generate_welcome(profile)

    run_daily_check()

    agent = build_agent(profile.as_context())
    asyncio.run(chat_loop(agent, profile))


if __name__ == "__main__":
    run()
