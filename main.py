# main.py
# Entry point for MyPudding — the lifelong health companion agent.
#
# Responsibilities:
#   1. On launch, determine if a daily check-in has already run today.
#   2. If not, start the daily check-in flow (ask about current discomfort,
#      follow up on each symptom, and give recommendations if needed).
#   3. After check-in, enter the interactive Q&A loop where the user can
#      ask anything about their health or their partner's health.

from config import client, MODEL


def test_api():
    message = client.messages.create(
        model=MODEL,
        max_tokens=64,
        messages=[{"role": "user", "content": "Reply with exactly: API connection successful."}],
    )
    print(message.content[0].text)


if __name__ == "__main__":
    test_api()
