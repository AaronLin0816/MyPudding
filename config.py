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


def stream_llm(messages) -> str:
    """
    Stream an LLM response word-by-word to stdout. Returns the full text.
    Tokens are buffered until a whitespace boundary is reached so output
    always advances one complete word at a time.
    """
    full_parts: list[str] = []
    buffer = ""

    for chunk in llm.stream(messages):
        buffer += chunk.content
        # Split on whitespace, keeping the delimiters
        while True:
            space_idx = next(
                (i for i, c in enumerate(buffer) if c in " \n\t"), -1
            )
            if space_idx == -1:
                break
            word = buffer[: space_idx + 1]   # word + its trailing whitespace
            print(word, end="", flush=True)
            full_parts.append(word)
            buffer = buffer[space_idx + 1 :]

    # Flush any trailing word without trailing whitespace
    if buffer:
        print(buffer, end="", flush=True)
        full_parts.append(buffer)

    print()
    return "".join(full_parts)
