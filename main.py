# main.py
# Entry point for MyPudding — the lifelong health companion agent.

from datetime import date
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, MessagesState, START, END

from config import llm
from prompts.system import SYSTEM_PROMPT
from models.user import UserProfile, FIELD_PROMPTS
from tools.daily_check import run_daily_check


# ---------------------------------------------------------------------------
# Graph node
# ---------------------------------------------------------------------------

def chat_node(state: MessagesState):
    """Core LLM node: prepends system prompt + user profile, then calls the model."""
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}


# ---------------------------------------------------------------------------
# Build graph
# ---------------------------------------------------------------------------

def build_graph():
    graph = StateGraph(MessagesState)
    graph.add_node("chat", chat_node)
    graph.add_edge(START, "chat")
    graph.add_edge("chat", END)
    return graph.compile()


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

def generate_welcome(profile: UserProfile) -> tuple[UserProfile, str]:
    """
    If the profile has no name, run onboarding first then produce a
    first-time welcome. Otherwise produce a returning-user welcome.
    Returns the (possibly updated) profile and the welcome string.
    """
    today = date.today().strftime("%A, %B %d, %Y")

    if not profile.name:
        # First-time user: collect required fields, then welcome as new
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
        # Returning user: personalised greeting
        prompt = (
            f"Today is {today}. "
            f"Here is the returning user's profile:\n{profile.as_context()}\n"
            "Greet them warmly by name in one short paragraph. Mention today's "
            "date naturally, wish them well, and invite them to share how they "
            "are feeling. Do not list the profile fields back to them."
        )

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ]
    return profile, llm.invoke(messages).content


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def run():
    app = build_graph()

    profile = UserProfile.load()
    profile, welcome = generate_welcome(profile)
    print(f"Pudding: {welcome}\n")

    run_daily_check()

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("quit", "exit"):
            print("Pudding: Take care! See you tomorrow.")
            break
        if not user_input:
            continue

        # Build context: profile summary + current user message only
        context = SystemMessage(content=f"Here is the current user's profile:\n{profile.as_context()}")
        messages = [context, HumanMessage(content=user_input)]

        result = app.invoke({"messages": messages})
        reply = result["messages"][-1].content
        print(f"\nPudding: {reply}\n")


if __name__ == "__main__":
    run()
