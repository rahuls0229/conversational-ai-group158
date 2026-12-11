# Returns and Refund Assistant

Conversational AI - Assignment 1 (Phase I), **Group 158**.

A task-oriented assistant that collects an order ID and return reason, applies a sample returns policy,
explains refund / exchange options, and starts a **mock** return only after the user confirms.
All data is synthetic (`data/orders.json`, `data/policy.json`); no real services or PII are used.

## Setup and run (Python 3.8+)

```bash
pip install -r requirements.txt

# Chat in the terminal
PYTHONPATH=src ASSISTANT_TODAY=2026-11-30 python3 -m returns_assistant.cli

# Or a browser chat page (Streamlit, http://localhost:8501)
python3 -m streamlit run app.py

# Or run the HTTP API (POST /chat, GET /health)
PYTHONPATH=src ASSISTANT_TODAY=2026-11-30 python3 -m uvicorn returns_assistant.api:app --port 8000
curl -X POST localhost:8000/chat -H 'content-type: application/json' \
     -d '{"session_id":"demo","message":"return ORD-1001 headphones, they are defective"}'

# Tests (33) and the five scenario transcripts
python3 -m pytest -q
python3 scripts/run_scenarios.py          # add --md for Markdown (see docs/transcripts.md)
```

`ASSISTANT_TODAY` pins the date used for return-window checks (see `.env.example`); the sample orders
are built around 2026-11-30.

## Architecture

```
user text -> nlu.parse (intents + slots) -> dialogue (state update, validation, corrections)
          -> policy.evaluate (eligibility, fees, options) -> services (order lookup / create return)
          -> nlg (response text) -> user
```

| Module | Responsibility |
|---|---|
| `src/returns_assistant/nlu.py` | Rule/regex intent and slot extraction (order ID, reason, refund/exchange, item, yes/no, cancel, out-of-scope, policy questions). Never decides policy. |
| `src/returns_assistant/state.py` | `DialogueState`: order, item, reason, resolution, what the bot is awaiting, history. Serialisable. |
| `src/returns_assistant/dialogue.py` | Dialogue manager: slot filling, validation, corrections (re-checks dependents), confirmation gate, error handling. |
| `src/returns_assistant/policy.py` | Deterministic policy engine: return windows, final-sale/non-returnable rules, fees, refund/exchange options. |
| `src/returns_assistant/services.py` | Mock back end: `OrderService` (lookup) and `ReturnService` (write, returns `RET-YYYYMMDD-NNNN`), with failure injection. |
| `src/returns_assistant/nlg.py` | Templated responses; all numbers/IDs come from policy and service results, so nothing is invented. |
| `src/returns_assistant/cli.py`, `api.py`, `app.py` | Interfaces: terminal chat, FastAPI service, Streamlit chat page. |

Design choices: a rule-based NLU and template NLG keep behaviour deterministic and testable and prevent the
assistant from inventing data or claiming actions it did not perform. A hosted LLM for extraction/phrasing is
a planned Phase II extension.

Diagrams: [docs/architecture.png](docs/architecture.png) (components and data flow) and
[docs/dialogue_states.png](docs/dialogue_states.png) (dialogue state machine).

## Sample data

| Order | Purpose |
|---|---|
| ORD-1001 | Two items (headphones, phone case): multi-item / ambiguity, within window |
| ORD-1002 | Electronics delivered 20 days ago: outside 15-day window |
| ORD-1003 | Apparel delivered 90 days ago: outside 30-day window |
| ORD-1004 | Final-sale item |
| ORD-1005 | Not yet delivered |
| ORD-1006 | T-shirt (exchange out of stock) and an already-returned item |
| ORD-1007 | Perishable (non-returnable) |

## Scenarios covered

| ID | Goal | Highlights |
|---|---|---|
| S1 | Defective headphones, refund | several details in one message, confirm, return ID |
| S2 | Phone case exchange | multi-turn, asks for missing order/item/reason |
| S3 | Corrections | refund -> exchange, then item changed; fees recomputed |
| S4 | Speaker outside window | policy rejection with warranty hint |
| S5 | Unknown order, ambiguous item | not found, disambiguation, ordinal reply |

Full transcripts: [docs/transcripts.md](docs/transcripts.md). Negative/edge tests (service errors, malformed
ID, empty/gibberish/overlong input, out-of-scope, already returned, declined confirmation) are in
`tests/test_assistant.py`.

BITS Prayogshala run (repository cloned from GitHub, `33 passed`, Streamlit page for S1-S5):
[docs/screenshots/](docs/screenshots/).

## Known limitations

- Rule-based NLU: unusual phrasing or typos may not be understood.
- One item per return request; English only; in-memory sessions and return records (optional JSON store path in `ReturnService`).
- Mock data and a single sample policy; no order lookup by phone number.

## Phase II ideas

LLM-assisted extraction and phrasing, retrieval over a longer policy document, evaluation harness,
security hardening and AgentOps (not implemented in Phase I).

## Team / ownership (fill in)

| Member | Registration no. | GitHub |
|---|---|---|
| Suvradip Paul | 2025AA05044 | [suvradip-bits](https://github.com/suvradip-bits) |
| Rahul Shelke | 2025AA05484 | [rahuls0229](https://github.com/rahuls0229) |
| Rahul Mugada | 2025AA05610 | |
| Sachidananda | 2025AA05391 | |

Module owners (from the commit history):

| Member | Reg. No. | Module | Files | Commits |
|---|---|---|---|---|
| 1 - Suvradip Paul | 2025AA05044 | NLU | `nlu.py` | [833430e](https://github.com/rahuls0229/conversational-ai-group158/commit/833430e), [85de2d9](https://github.com/rahuls0229/conversational-ai-group158/commit/85de2d9) |
| 2 - Rahul Shelke | 2025AA05484 | Dialogue manager and state | `dialogue.py`, `state.py` | [07876ba](https://github.com/rahuls0229/conversational-ai-group158/commit/07876ba) |
| 3 - Rahul Shelke | 2025AA05484 | Policy engine and mock services | `policy.py`, `services.py`, `data/` | [07876ba](https://github.com/rahuls0229/conversational-ai-group158/commit/07876ba) |
| 4 - Rahul Shelke | 2025AA05484 | Interfaces, NLG and tests | `nlg.py`, `cli.py`, `api.py`, `app.py`, `tests/` | [07876ba](https://github.com/rahuls0229/conversational-ai-group158/commit/07876ba), [153fefb](https://github.com/rahuls0229/conversational-ai-group158/commit/153fefb) |

Suvradip's pull request [#1](https://github.com/rahuls0229/conversational-ai-group158/pull/1) also changed
`dialogue.py`, `nlg.py`, `services.py` and `tests/` (commits [85de2d9](https://github.com/rahuls0229/conversational-ai-group158/commit/85de2d9)
and [3dde3e7](https://github.com/rahuls0229/conversational-ai-group158/commit/3dde3e7)).
