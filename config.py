# config.py
# Central configuration: model IDs, data file paths, and app-level constants.

import os
import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-4-5-20251001"

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
