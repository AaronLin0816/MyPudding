# server.py
# FastAPI web server for the MyPudding health companion chatbot.

import os
import json
from datetime import date, timedelta

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage

from config import llm
from prompts.system import SYSTEM_PROMPT
from models.user import UserProfile, FIELD_PROMPTS
from agents.agent_loop import run_turn
from tools.daily_check import (
    load_symptoms, save_symptoms, DATES_PARTNER_DIR,
    generate_followup_text, generate_advice_text,
    generate_partner_tip_text, is_resolved_async,
)

load_dotenv()

app = FastAPI(title="MyPudding")

print("Com into the server")
# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def generate_welcome(profile: UserProfile) -> str:
    today = date.today().strftime("%A, %B %d, %Y")
    if not profile.name:
        prompt = (
            f"Today is {today}. "
            "The user has just set up their profile for the first time. "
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
    result = await llm.ainvoke(messages)
    return result.content


# ---------------------------------------------------------------------------
# REST endpoints (onboarding only)
# ---------------------------------------------------------------------------

@app.get("/api/init")
def init():
    """Check whether the profile needs onboarding."""
    profile = UserProfile.load()
    missing = profile.missing_fields()
    if missing:
        return {"needs_onboarding": True, "prompts": {f: FIELD_PROMPTS[f] for f in missing}}
    return {"needs_onboarding": False}


class OnboardRequest(BaseModel):
    name: str
    birthday: str
    gender: str


@app.post("/api/onboard")
def onboard(data: OnboardRequest):
    """Save initial profile fields."""
    profile = UserProfile.load()
    profile.name = data.name.strip()
    profile.birthday = data.birthday.strip()
    profile.gender = data.gender.strip()
    profile.save()
    return {"success": True}


# ---------------------------------------------------------------------------
# WebSocket — welcome → daily check → free chat
# ---------------------------------------------------------------------------

@app.websocket("/ws/chat")
async def chat_ws(websocket: WebSocket):
    await websocket.accept()
    profile = UserProfile.load()
    print("This is chat_ws")
    async def send(text: str) -> None:
        await websocket.send_json({"type": "response", "content": text})

    async def recv() -> str:
        raw = await websocket.receive_text()
        try:
            return json.loads(raw).get("message", "").strip()
        except (json.JSONDecodeError, AttributeError):
            return ""

    async def send_error(msg: str) -> None:
        try:
            await websocket.send_json({"type": "error", "content": msg})
        except Exception:
            pass

    try:
        # 1. Welcome
        print("Here is welcom")
        await send(await generate_welcome(profile))
        print("Welcome finished")
        # 2. Daily check
        today = date.today()
        user_symptoms    = load_symptoms(today)
        partner_symptoms = load_symptoms(today, dates_dir=DATES_PARTNER_DIR)

        if user_symptoms or partner_symptoms:
            print("Daily checking needed!")
            await send("Before we get started, let me check in on how you've been feeling.")

            ongoing_user = []
            for symptom in user_symptoms:
                await send(await generate_followup_text(symptom, "user"))
                reply = await recv()
                if await is_resolved_async(symptom["name"], reply):
                    await send(f"Really glad to hear your {symptom['name']} has improved! I'll stop tracking that one.")
                else:
                    await send(await generate_advice_text(symptom))
                    ongoing_user.append(symptom)

            ongoing_partner = []
            if partner_symptoms:
                await send("Now let me also check in on your partner.")
            for symptom in partner_symptoms:
                await send(await generate_followup_text(symptom, "partner"))
                reply = await recv()
                if await is_resolved_async(symptom["name"], reply):
                    await send(f"Glad to hear your partner's {symptom['name']} has improved! I'll stop tracking that one.")
                else:
                    await send(await generate_partner_tip_text(symptom))
                    ongoing_partner.append(symptom)

            if ongoing_user:
                save_symptoms(today + timedelta(days=1), ongoing_user)
            if ongoing_partner:
                save_symptoms(today + timedelta(days=1), ongoing_partner, dates_dir=DATES_PARTNER_DIR)

        # 3. Free chat
        print("This is free chat")
        system_prompt = (
            f"{SYSTEM_PROMPT}\n\n"
            f"## Current user profile\n{profile.as_context()}"
        )
        history = []

        while True:
            user_input = await recv()
            if not user_input:
                continue

            try:
                print("Try to run run_turn")
                full_text, history, tool_calls = await run_turn(
                    user_input, history, profile, system_prompt
                )
                if tool_calls:
                    print("We have tool calls")
                    await websocket.send_json({
                        "type": "tool_calls",
                        "trigger": user_input,
                        "calls": tool_calls,
                    })
                await send(full_text)
            except Exception as e:
                print(f"Agent error: {e}")
                await send_error("Sorry, something went wrong. Please try again!")

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket handler error: {e}")
        await send_error("A connection error occurred. Please refresh the page.")


# ---------------------------------------------------------------------------
# Static files (must be mounted last)
# ---------------------------------------------------------------------------

app.mount("/", StaticFiles(directory="static", html=True), name="static")
