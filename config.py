# config.py
# Central configuration: model IDs, data file paths, and app-level constants.

import os
import anthropic
from langchain_anthropic import ChatAnthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-4-5-20251001"

# Raw Anthropic client — used for direct API calls where needed
client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

# LangChain-compatible chat model — used by LangGraph nodes
llm = ChatAnthropic(model=MODEL)
