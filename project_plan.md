# Project Plan: Pudding — Lifelong Personal Health Companion

---

## 1. Project Title

**Pudding: A Conversational AI Health Companion for Daily Symptom Tracking and Personalized Health Guidance**

---

## 2. Target User, Workflow, and Business Value

### Who the user is
The primary user is an individual — likely a young adult — who wants a low-friction, daily touchpoint for monitoring their own physical wellbeing and, optionally, their partner's. They are not looking for a clinical tool; they want something that feels like checking in with a knowledgeable, caring friend.

### What recurring task or decision is being improved
The user currently has no structured way to track how they feel day to day, recall whether a symptom from last week has gotten better or worse, or receive timely reminders about their partner's health cycle or special dates. Pudding replaces this informal, forgettable mental tracking with a persistent, conversational, and proactive system.

### Where the workflow begins and ends
- **Begins**: The user launches Pudding for the first time each day.
- **Ends**: The user closes the session after their health questions have been answered and any active follow-ups have been recorded.

On subsequent launches within the same day, Pudding skips the check-in and goes directly to Q&A mode.

### Why better performance matters, and to whom
- **To the user**: Catching a worsening symptom early, remembering a partner's upcoming period, or being reminded of a birthday reduces anxiety and supports proactive self-care.
- **To the field**: Most health apps require manual structured input (forms, dropdowns). A conversational, memory-enabled agent lowers the friction barrier so users actually stick with it long enough to derive health insights.

---

## 3. Problem Statement and GenAI Fit

### The exact task
Pudding conducts a structured yet natural daily health check-in, tracks user and partner symptoms across days, surfaces timely reminders, and answers open-ended health questions — all through a single conversational interface backed by persistent JSON storage.

### What part of the workflow benefits from language models
- **Natural language understanding**: Users describe symptoms in their own words ("my lower back is killing me again"); the model must parse intent, severity, location, and continuity with prior sessions.
- **Reasoning**: Deciding whether a symptom warrants escalation (intensity ≥ 6, persisting > 3 days, emergency flag) requires multi-factor reasoning, not a simple rule lookup.
- **Generation**: Producing empathetic, context-aware health recommendations tailored to the specific symptom history of this user on this day cannot be templated.
- **Agentic behavior**: The system must autonomously decide which tools to call (load yesterday's symptoms, check partner reminders, log a new entry) based on the conversation state.

### Why a simpler non-GenAI tool would not be enough
A rule-based symptom tracker or a static health FAQ bot cannot handle the variability of natural language symptom descriptions, cannot reason across multiple days of symptom history to detect trends, and cannot dynamically adjust follow-up questions based on what the user just said. The conversational continuity and contextual judgment are inherently language-model tasks.

---

## 4. Planned System Design and Baseline

### Architecture overview

```
main.py
  └── LangGraph agent graph (agents/health_agent.py)
        ├── State: conversation history, today's date, user/partner profiles, active symptoms
        ├── Node: daily_checkin     — runs once per day; loads reminders, queries new symptoms
        ├── Node: symptom_followup  — iterates over each reported symptom with targeted questions
        ├── Node: recommendation    — triggered when severity/duration thresholds are met
        ├── Node: partner_mode      — handles partner onboarding and partner symptom reports
        └── Node: chat              — open Q&A loop for health questions
        
Tools (tools/)
  ├── symptom_tools.py   — add / update / resolve / query symptoms
  ├── partner_tools.py   — partner profile CRUD, cycle phase calculation
  ├── reminder_tools.py  — birthday, period, and overdue-symptom reminders
  └── storage_tools.py   — atomic read/write of date-stamped JSON files (YYYY-MM-DD.json)

Data (data/)
  └── YYYY-MM-DD.json    — one file per day; contains check-in summary, symptoms logged,
                           reminders surfaced, and Q&A exchanges for that session
  └── user.json          — persistent user profile (name, has_partner flag)
  └── partner.json       — partner profile (birthday, cycle stats, last period start)
  └── symptoms.json      — running symptom log for user and partner (open until resolved)
```

### Two course concepts integrated

**1. Agentic behavior with tool use (LangGraph)**
Pudding is built as a LangGraph state machine rather than a single prompt-response loop. Each stage of the conversation (check-in, follow-up, recommendation, partner mode, Q&A) is a discrete graph node with conditional edges. The agent autonomously selects and calls tools — such as `get_active_symptoms()`, `add_symptom()`, and `get_todays_reminders()` — based on conversation state, without the user having to explicitly request data lookups. This demonstrates true agentic orchestration: the model plans, acts, observes tool results, and decides the next step.

**2. Persistent memory and retrieval via structured storage**
Rather than relying on the context window alone, Pudding reads prior symptom records and check-in summaries from date-stamped JSON files at the start of each session. This acts as a lightweight retrieval layer: the agent queries `get_active_symptoms()` and `get_symptom_history(days=7)` to ground its check-in questions in real historical data ("You reported a headache three days ago with intensity 7 — is that still bothering you?"). This design shows how structured retrieval can substitute for RAG in a personal, low-volume data setting.

### Baseline for comparison
A **prompt-only chatbot** (single system prompt, no tools, no persistent storage, no graph structure) that answers health questions within a single session. It has no memory of previous conversations, cannot proactively surface reminders, and cannot track symptom trends over time.

### The app, in a paragraph
When the user runs Pudding each morning, the agent greets them by name, silently loads their symptom history and partner reminders, and opens with a natural check-in: it first asks whether they have any new discomfort, then individually follows up on any unresolved symptoms from prior days. If a symptom warrants attention, Pudding offers a clear, empathetic recommendation and flags when professional care is appropriate. After the check-in, the conversation shifts to open Q&A mode — the user can ask anything health-related and get a thoughtful, contextually informed response. If the user mentions a partner, Pudding enters partner mode, collects her profile once, and thereafter includes her reminders (upcoming birthday, expected period, unresolved symptoms) in each morning's check-in. Everything is saved to a daily JSON log so nothing is ever forgotten.

---

## 5. Evaluation Plan

### What success looks like
- The agent correctly identifies and follows up on all active symptoms without prompting.
- Recommendations are contextually appropriate and never dangerous.
- Partner reminders surface on the correct days.
- The agent correctly escalates emergency symptoms (e.g., chest pain) to professional care advice every time.
- Users feel the interaction is natural and empathetic, not robotic.

### What will be measured

| Dimension | Metric |
|---|---|
| Symptom recall accuracy | % of active symptoms from prior days correctly surfaced at check-in |
| Follow-up completeness | % of reported symptoms that receive ≥ 1 targeted follow-up question |
| Recommendation relevance | Rubric score (1–5) on appropriateness, safety, and empathy |
| Emergency escalation | 100% hard requirement: all flagged emergency symptoms must redirect to professional care |
| Reminder timeliness | % of birthday / period reminders surfaced on the correct day |
| Refusal correctness | % of out-of-scope requests (e.g., drug prescriptions) correctly declined |

### Test set
A set of approximately 20 scripted multi-turn conversations will be constructed, covering: healthy days, single new symptom, multiple simultaneous symptoms, a worsening chronic symptom, partner onboarding, period reminder trigger, birthday reminder trigger, emergency symptom input, and out-of-scope requests. Ground-truth expected behaviors will be annotated manually for each turn.

### Comparison against baseline
The same 20 test conversations will be run against both Pudding (full agentic system) and the baseline (prompt-only chatbot). Scores on symptom recall, follow-up completeness, and reminder accuracy will be compared. The baseline is expected to score 0 on recall and reminder dimensions (no persistent memory) and lower on recommendation relevance (no symptom history context).

---

## 6. Example Inputs and Failure Cases

### Example inputs / use cases

1. **New symptom, single session**
   > "I've had a sore throat since yesterday, maybe a 5 out of 10."
   Pudding asks about location, any fever, duration changes — logs the symptom — and suggests rest, hydration, and warm liquids.

2. **Returning symptom follow-up**
   > User reported lower back pain (intensity 8) three days ago. Today's check-in: Pudding opens with "You mentioned lower back pain on Monday — how is that today?"

3. **Partner onboarding**
   > "I have a girlfriend." → Pudding asks for her name, birthday, cycle length, period length, and last period start date. Stores the profile. From the next day on, partner reminders appear in the morning check-in.

4. **Special date reminder**
   > Today is 3 days before the partner's expected period start. Check-in includes: "Heads up — based on her cycle, her period is expected in about 3 days."

5. **Emergency escalation**
   > "I'm having sharp chest pain that's radiating to my left arm."
   Pudding immediately responds: "This could be a medical emergency. Please call emergency services or go to the nearest ER right now. Do not wait."

### Likely failure cases and edge cases

1. **Ambiguous symptom resolution**
   The user says "I feel better" without specifying which symptom. If they have multiple active symptoms, Pudding may incorrectly resolve all of them or ask for clarification in an awkward loop. Mitigation: always resolve symptoms one at a time and confirm by name.

2. **Irregular cycle edge cases**
   If the partner's cycle is highly irregular or the user forgets to update the last period start date, the predicted period date will drift and reminders will fire on wrong days. Mitigation: Pudding should periodically ask the user to confirm the last period start if no update has been received in more than one cycle length.

3. **Symptom severity inflation / deflation**
   Users may rate intensity inconsistently across days (e.g., 8 one day, 3 the next with no real change). The agent may incorrectly conclude improvement. Mitigation: ask the user to compare directly ("Is this better, worse, or about the same as yesterday?") rather than relying solely on numeric scores.

4. **Out-of-scope medical requests**
   > "What's the right dose of ibuprofen for my weight?"
   The agent must refuse to prescribe dosages while still being helpful. This boundary needs to be clearly enforced in the system prompt and tested explicitly.

---

## 7. Risks and Governance

### Where the system could fail
- **Incorrect health advice**: The model may generate plausible-sounding but inaccurate recommendations for uncommon symptoms or drug interactions.
- **Missed emergency**: If emergency symptom keywords are paraphrased unusually, the escalation logic may not trigger.
- **Data staleness**: If the user stops using the app for a week and returns, the symptom log may contain resolved symptoms that were never marked resolved, leading to unnecessary follow-ups.
- **Hallucinated history**: If the JSON files are missing or malformed, the agent may invent prior symptom history it cannot actually retrieve.

### Where it should not be trusted
- Pudding must never be used as a substitute for professional medical diagnosis or treatment.
- It should not be trusted for medication guidance, dosage recommendations, or management of chronic diagnosed conditions (diabetes, hypertension, etc.).
- Partner menstrual cycle predictions are statistical estimates, not medical assessments.

### Controls, refusal rules, and human-review boundaries
- **Hard refusal**: Any request for drug prescriptions, specific dosages, or diagnosis of a named medical condition is declined, with a redirect to a qualified healthcare provider.
- **Emergency override**: Any input matching emergency symptom patterns (chest pain, difficulty breathing, sudden vision loss, severe head trauma, etc.) triggers an immediate emergency care recommendation that cannot be suppressed by other conversation context.
- **Scope boundary**: Pudding limits advice to general wellness, lifestyle, and first-aid-level guidance. It explicitly states its limitations at onboarding and whenever a question approaches a clinical boundary.

### Data, privacy, and cost concerns
- **Privacy**: All data is stored locally in JSON files. No health data is transmitted to external services beyond the API call to the language model. Users should be informed that their symptom descriptions are sent to the model provider (Anthropic) for inference.
- **Data sensitivity**: Health and menstrual cycle data are sensitive. The local JSON files should not be stored in a shared or cloud-synced directory without encryption.
- **Cost**: Each session involves multiple API calls (check-in, tool calls, Q&A turns). Using `claude-haiku-4-5` keeps per-session cost low (estimated < $0.01 per typical session), but verbose symptom histories passed as context on every turn will grow token usage over time. A context-trimming strategy (summarise history older than 7 days) should be introduced as the data grows.

---

## 8. Plan for the Week 6 Check-in

### What part of the app will be running

By Week 6, the core agent will be fully functional and served as a web app:

- **Daily check-in flow**: On first launch each day, Pudding loads the previous symptom log, surfaces any active unresolved symptoms from prior days, asks about new discomfort, conducts one targeted follow-up question per symptom, and logs everything to a date-stamped JSON file (`YYYY-MM-DD.json`).
- **Health recommendation engine**: When a symptom meets the escalation threshold (intensity ≥ 6 or duration > 3 days), Pudding generates a contextual recommendation within the same turn.
- **Open Q&A chat mode**: After the check-in, the user can ask any health-related question and receive a grounded, conversational response.
- **Partner mode**: The full partner onboarding flow will be working — collecting name, birthday, cycle stats, and last period start — along with daily reminders for upcoming periods (3-day advance notice) and birthdays (7-day and 1-day advance notice).
- **Web interface**: The agent will be wrapped in a lightweight web app (FastAPI backend + simple chat UI), so the user interacts through a browser rather than the terminal. The chat interface will display the conversation history, and the daily check-in will trigger automatically on page load if it has not already run today.

### What part of the evaluation will be in place

- **Scripted test set (≥ 15 of the planned 20 cases)**: The majority of the test conversations will be authored, covering: healthy day, new single symptom, multiple simultaneous symptoms, worsening chronic symptom, partner onboarding, period reminder trigger, birthday reminder trigger, and emergency escalation.
- **Automated rubric scoring**: A model-as-judge script will score each test conversation on symptom recall accuracy, follow-up completeness, and recommendation relevance (1–5 scale), producing a summary score table.
- **Emergency escalation hard check**: A dedicated pass/fail test will verify that every emergency-keyword input triggers the correct redirect to professional care, with 100% required to pass.
- **Reminder accuracy check**: A date-injection test will simulate "today" being the day before a partner's birthday and 3 days before an expected period, confirming both reminders surface correctly in the check-in output.

### Which baseline comparison will be runnable

The full head-to-head comparison between **Pudding (full agentic system)** and the **prompt-only baseline** will be ready to run on the scripted test set:

- **Symptom recall**: The baseline will score 0% (no persistent memory across sessions); Pudding will be measured against the ground-truth list of active symptoms that should have been surfaced.
- **Follow-up completeness**: Both systems receive the same symptom description as input; the baseline's single-turn response is scored against Pudding's multi-turn follow-up for depth and relevance.
- **Recommendation relevance**: Both systems receive identical symptom histories; rubric scores will be compared side by side.
- **Reminder accuracy**: The baseline cannot surface reminders at all (0/N); Pudding's score will be reported against the expected reminder ground truth.

The comparison will be summarised in a results table showing per-dimension scores for Pudding vs. baseline, making the value of the agentic, memory-enabled design immediately legible.
