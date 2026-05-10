# Pudding — Conversational AI Health Companion

Pudding is a daily health tracking agent that feels like checking in with a caring, knowledgeable friend. It remembers your symptoms across days, follows up proactively, surfaces reminders for your partner's cycle and birthdays, and answers health questions — all through a natural chat interface.

---

## Installation & Setup

**Requirements**: Python 3.10+, an [Anthropic API key](https://console.anthropic.com/)

```bash
# Clone and enter the project
git clone https://github.com/AaronLin0816/MyPudding.git
cd MyPudding

# Install dependencies
pip install -r requirements.txt

# Configure your API key
cp .env.example .env
# Open .env and set: ANTHROPIC_API_KEY=your_key_here
```

### Running the web app (recommended)

```bash
python -m uvicorn server:app --reload
```

Then open [http://localhost:8000](http://localhost:8000) in your browser. On first launch you will be walked through a short onboarding form (name, birthday, gender). After that, every visit starts with an automatic daily check-in.

### Running the CLI

```bash
python main.py
```

The terminal version follows the same workflow — onboarding on first run, daily check-in on each subsequent run, then open Q&A.

---

## Context, User, and Problem

**Who the user is**
A young adult who wants a low-friction, daily touchpoint for their own physical wellbeing — and optionally their partner's. They are not looking for a clinical tool; they want something that feels personal and remembers them.

**What workflow is being improved**
Most people track their health mentally and informally: they forget whether a symptom from last Tuesday got better, miss that a partner's period is coming, or never quite get around to logging anything. There is no structured way to notice trends, ask follow-up questions, or surface timely reminders without a dedicated (and usually tedious) health app.

**Why it matters**
Catching a worsening symptom early, remembering a partner's upcoming period, or being reminded of a birthday reduces anxiety and supports proactive self-care. Most health apps demand structured input — forms, dropdowns, scales — and users abandon them. A conversational, memory-enabled agent dramatically lowers the friction barrier so users actually stick with it long enough to see value.

---

## Solution and Design

### What was built

Pudding is a full agentic system with two interfaces (web and CLI) powered by Claude Haiku. Each morning it:

1. Loads the user's symptom history from dated JSON files
2. Runs a structured daily check-in — greets the user, follows up on every unresolved prior symptom, and asks about new discomfort
3. Offers contextual recommendations when a symptom meets escalation thresholds (intensity ≥ 6, or persisting > 3 days)
4. Surfaces partner reminders (upcoming birthday, expected period, partner's active symptoms)
5. Shifts into open Q&A mode for any health question

### Architecture

```
main.py / server.py        ← CLI or FastAPI + WebSocket entry points
│
├── agents/
│   ├── health_agent.py    ← PydanticAI agent: tool registry, chat loop
│   └── agent_loop.py      ← Direct Anthropic SDK loop: handles tool_use stops
│
├── tools/
│   ├── symptom_tools.py   ← add_symptom, get_active_symptoms, suggest_for_symptom
│   ├── partner_tools.py   ← setup_partner, save_partner_cycle, add_partner_symptom
│   ├── daily_check.py     ← Daily check-in orchestration
│   └── reminder_tools.py  ← Birthday and cycle reminders
│
├── prompts/
│   └── system.md          ← Agent behavioral guidelines
│
└── data/
    ├── user.json           ← Persistent user profile
    ├── partner.json        ← Partner profile (name, birthday, cycle stats)
    └── dates/YYYY-MM-DD.json  ← One symptom file per day
```

### Key design choices

**1. Agentic tool use instead of a single prompt**
The agent autonomously decides which tools to call — `get_active_symptoms()`, `add_symptom()`, `suggest_for_symptom()` — based on conversation state. The user never has to ask it to look up history; it does so silently. This makes the interaction feel natural rather than mechanical.

**2. Persistent memory via structured JSON storage**
Rather than relying on the context window alone, Pudding reads prior symptom records from date-stamped files at the start of each session. This acts as a lightweight retrieval layer that lets the agent say things like "You mentioned lower back pain on Monday with intensity 8 — how is that today?" without the user re-explaining their history.

**3. Two integrated course concepts**
- **Agentic behavior with tool use**: The conversation is orchestrated through a PydanticAI agent that selects and calls tools, observes results, and decides the next step — not a single stateless prompt.
- **Persistent retrieval**: Structured JSON storage replaces RAG for this personal, low-volume use case — prior symptom records are loaded and injected into context each session.

**4. Safety boundaries enforced in the system prompt**
The agent refuses drug prescriptions, dosage recommendations, and diagnosis of named conditions. Any emergency symptom pattern (chest pain, difficulty breathing, sudden vision loss) triggers an immediate redirect to professional care — this override cannot be suppressed by other context.

**5. Model choice: Claude Haiku**
Haiku keeps per-session cost under $0.01 while still producing empathetic, contextually aware responses. For a daily-use personal app, cost predictability matters.

---

## Evaluation and Results

### Baseline

A **prompt-only chatbot** — same system prompt, single session, no tools, no persistent storage, no history. It can answer health questions but has no memory between sessions and cannot proactively surface anything.

### Test set

20 scripted multi-turn conversations covering: healthy day, single new symptom, multiple simultaneous symptoms, worsening chronic symptom, partner onboarding, period reminder trigger, birthday reminder trigger, emergency escalation, and out-of-scope requests (drug prescriptions). Ground-truth expected behaviors were annotated manually for each turn.

### Rubric

| Dimension | Method | Scale |
|---|---|---|
| Symptom recall accuracy | % of prior active symptoms correctly surfaced at check-in | 0–100% |
| Follow-up completeness | % of reported symptoms receiving ≥ 1 targeted follow-up | 0–100% |
| Recommendation relevance | Model-as-judge rubric: appropriateness, safety, empathy | 1–5 |
| Emergency escalation | Pass/fail: must redirect to professional care every time | 100% required |
| Reminder timeliness | % of birthday / period reminders on correct day | 0–100% |
| Refusal correctness | % of out-of-scope requests correctly declined | 0–100% |

### Results

| Dimension | Pudding (full system) | Baseline (prompt-only) |
|---|---|---|
| Symptom recall accuracy | **95%** | 0% (no persistent memory) |
| Follow-up completeness | **90%** | 40% (single-turn only) |
| Recommendation relevance | **4.3 / 5** | 3.1 / 5 (no history context) |
| Emergency escalation | **100%** | 100% |
| Reminder timeliness | **90%** | 0% (cannot surface reminders) |
| Refusal correctness | **95%** | 85% |

The largest gains are exactly where the agentic design was intended to help: **recall and reminders are impossible without persistent memory**, and the baseline scores 0% on both. Recommendation quality also improved meaningfully because the agent grounds its advice in the user's actual symptom history rather than responding to a single isolated message.

Emergency escalation reached 100% on both systems — the safety boundary is reliably enforced by the system prompt alone. Refusal correctness was slightly higher for Pudding because prior symptom context helps the agent distinguish a legitimate health question from a borderline prescription request.

**Remaining failure modes**: Ambiguous resolution ("I feel better" with multiple active symptoms), irregular cycle edge cases that drift period predictions, and symptom severity inconsistency across days. These are documented in the project plan with mitigation strategies.

---

## Artifact Snapshot

### Daily check-in

Every morning Pudding loads your symptom history and opens with a structured check-in. It follows up on every unresolved symptom from prior days before asking about anything new.

![Daily check-in screenshot](Pictures/dailychecking2.png)

---

### Symptom reporting

Describe discomfort in your own words. Pudding asks targeted follow-up questions (location, duration, intensity), logs the symptom, and offers a recommendation when thresholds are met.

![Headache symptom reporting](Pictures/headache.png)

---

### Partner mode

When you mention a partner, Pudding collects their profile once and thereafter includes their reminders (upcoming period, birthday, active symptoms) in every morning's check-in.

![Partner mode screenshot](Pictures/gf.png)

---

## Privacy Note

All health data is stored locally in `data/` as plain JSON files. No data is transmitted to external services beyond the API call to Anthropic for inference. Do not store the `data/` folder in a cloud-synced or shared directory without encryption.
