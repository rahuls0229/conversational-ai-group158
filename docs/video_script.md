# Video Notes and Speaking Script - Group 158 (Returns and Refund Assistant)

Target length: **16 minutes** (limit is 12-20). Four members, equal share of about 3.5 minutes each.
Each member must: (1) show their GitHub contribution, (2) explain one design decision, (3) run their
component or a test, (4) describe one technical challenge and how they fixed it.

Replace "Member 1-4" with real names and fill in your own commit links. The challenges below are real
issues hit while building this code. Only say them if they are true for you, and be ready to explain them
in your own words. Evaluators may ask questions.

## Time plan

| Time | Who | Content | Use case shown |
|---|---|---|---|
| 0:00-1:30 | All (Member 4 leads) | Intro, repo structure, start the app | S1 happy path (quick) |
| 1:30-5:00 | Member 1 | NLU (`nlu.py`) | S2 multi-turn |
| 5:00-8:30 | Member 2 | Dialogue manager and state (`dialogue.py`, `state.py`) | S3 correction |
| 8:30-12:00 | Member 3 | Policy and mock services (`policy.py`, `services.py`, `data/`) | S4 outside window, S5 not found |
| 12:00-15:30 | Member 4 | NLG, CLI/API, tests (`nlg.py`, `cli.py`, `api.py`, `tests/`) | API demo, full pytest run |
| 15:30-16:00 | All | Wrap-up, limitations, Phase II | - |

## Before recording (checklist)

- [ ] Terminal font large. Two terminals open in `/home/psht15h/workspace/ConvAI`. VS Code open on the repo.
- [ ] `git log --oneline --author` shows each member's commits. Open each member's commit/PR link in a tab.
- [ ] Run once as a dry run: `python3 -m pytest -q` shows 24 passed.
- [ ] Use the BITS Prayogshala environment and show a screenshot or terminal of it (assignment requirement).
- [ ] No secrets or personal data on screen. Close unrelated tabs.
- [ ] Use the pinned date so output matches the report: `ASSISTANT_TODAY=2026-11-30`.
- [ ] Record screen and voice. Each member speaks for their own part. Do not let one person speak for all four.
- [ ] After upload to Microsoft Stream, test playback and faculty access, then paste the link in the report.

Start command used throughout:

```bash
PYTHONPATH=src ASSISTANT_TODAY=2026-11-30 python3 -m returns_assistant.cli
```

---

## 0:00-1:30 - Shared introduction (Member 4 leads, each member says their own name)

**Show:** the repo in VS Code (folders `src/returns_assistant`, `data`, `tests`, `docs`, `scripts`), then the terminal.

**Say:**
- "Hello, we are Group 158 from Conversational AI. Our project is the Returns and Refund Assistant."
- Each member: "I am [name], registration number [reg], and I own [module]."
- "The problem: online shoppers need to know if an item can be returned, what they get back, and how to start the return. Our assistant collects the order ID and reason, applies a sample returns policy, explains refund or exchange options, and starts a mock return only after the user confirms."
- "All data is synthetic. Orders are in `data/orders.json` and the policy is in `data/policy.json`. No real services or personal data."
- "The pipeline is: user text, NLU, dialogue manager, policy engine, mock services, then response generation."
- Start the app with the command above. Say: "This is the startup command from our README."
- Quick S1 demo, type:
  1. `Hi, I want to return the wireless headphones from order ORD-1001, they stopped working`
  2. `refund`
  3. `yes`
- Point out: "One message gave the order, item and reason. The assistant asked for confirmation before creating return RET-20261130-0001."

---

## 1:30-5:00 - Member 1: NLU (`src/returns_assistant/nlu.py`)

**Show on screen:** your commits on GitHub, then `nlu.py` in VS Code. Point at `parse()`, `extract_order_id()`, `extract_reason()`, `extract_resolution()`, `match_items()`.

**Say (contribution):**
- "I built the natural language understanding module. It takes the user's text and returns an `Extraction` object: order ID, reason, refund or exchange, the item reference, and intents like yes, no, cancel, greeting, out-of-scope and policy question."
- "My commits are [link]. The main functions are `parse`, `extract_order_id`, `extract_reason` and `match_items`."

**Say (design decision):**
- "I used rules and regular expressions instead of an LLM for Phase I. The reason is that results are deterministic, testable, and the assistant cannot make up an order ID or reason. The trade-off is that unusual phrasing can be missed, so LLM extraction is a Phase II idea."
- "The NLU only extracts. It never decides policy and never looks anything up. The dialogue manager validates every value."

**Run (S2 multi-turn), type in the CLI:**
1. `I need to return something` (assistant asks for the order ID)
2. `ORD-1001` (assistant lists the two items)
3. `the phone case`
4. `it doesn't fit my phone` (reason = size or fit, assistant shows options)
5. `exchange`
6. `yes`

**Say while running:** "Details come across several turns. The assistant asks only for what is missing: order, then item, then reason."

**Run a unit test (second terminal):**

```bash
python3 -m pytest -q tests/test_assistant.py -k nlu
```

Say: "These tests check order ID extraction, several details in one message, and negated resolutions like 'exchange instead of a refund'."

**Challenge and fix (say in your own words):**
- "The user said 'it's the headphones that are too small, not the case'. My item matcher saw both words and picked the wrong item. I added `_NEGATED_CLAUSE`, which removes clauses after words like 'not' or 'instead of' before matching items. The same idea is used in `_NEGATED_RESOLUTION` so 'exchange instead of a refund' gives exchange."

---

## 5:00-8:30 - Member 2: Dialogue manager and state (`dialogue.py`, `state.py`)

**Show on screen:** your commits, `state.py` (`DialogueState`), and `dialogue.py` (`_handle`, `_apply_slots`, `_advance`, `_execute`).

**Say (contribution):**
- "I built the dialogue manager and the conversation state. `DialogueState` stores the order, the chosen item, the reason, the resolution, what the bot is waiting for (`awaiting`), the return ID and the history."
- "My commits are [link]. Main functions: `respond`, `_apply_slots`, `_advance` and `_execute`."

**Say (design decision):**
- "I used an explicit state machine with an `awaiting` field instead of letting a model decide the flow. After every turn `_advance` looks at which slots are missing and asks for the next one. This makes corrections simple: when a slot changes, we just recompute and everything that depended on it is re-checked."
- "A return is only written in `_execute`, and it is reached only from the confirm state after a yes. So the bot cannot claim an action it did not do."

**Run (S3 correction), type in a new CLI session:**
1. `I want to return the phone case from ORD-1001, it's too small`
2. `refund`
3. `actually I'd rather exchange it`
4. `sorry, it's the headphones that are too small, not the case`
5. `refund please`
6. `yes`

**Say while running:**
- After step 3: "The assistant says 'resolution changed from refund to exchange' and shows a new summary. Nothing was written yet."
- After step 4: "The item changed from Phone Case to Wireless Headphones. The policy was re-checked, and the refund is now Rs 2,499.15 because electronics have a 15 percent restocking fee plus Rs 50 shipping."
- After step 6: "Only now is the return created."

**Run a test:**

```bash
python3 -m pytest -q tests/test_assistant.py -k "t3 or t4 or t7 or n8"
```

Say: "These cover item correction, resolution correction, order change, and declining the confirmation, which creates nothing."

**Challenge and fix (say in your own words):**
- "At the confirmation step the user typed 'no, refund instead'. My first version treated any 'no' as declining the whole request. I changed the check so a 'no' only declines when the message has no new reason or resolution. Otherwise it is treated as a correction."

---

## 8:30-12:00 - Member 3: Policy engine and mock services (`policy.py`, `services.py`, `data/`)

**Show on screen:** your commits, `data/policy.json`, `data/orders.json`, `policy.py` (`ReturnPolicy.evaluate`), `services.py` (`OrderService`, `ReturnService`).

**Say (contribution):**
- "I built the policy engine and the mock back end. `evaluate` returns a `Decision`: eligible or not, a code like `WINDOW_EXPIRED`, and the refund and exchange options with exact amounts."
- "`OrderService.get_order` is the lookup. `ReturnService.create_return` is the write action. It creates IDs like RET-20261130-0001."
- "My commits are [link]."

**Say (design decision):**
- "All eligibility and money decisions are in one deterministic module that reads `policy.json`. The rules are data, not code: return windows by category, final-sale and perishable items, return shipping fee Rs 50, and restocking fee 15 percent for electronics. Responses use only these results, so there is no invented data."
- "I also added failure injection, `fail_lookups` and `fail_writes`, so we can test service errors on purpose."

**Run (S4 outside window), in the CLI:**
1. `Order ORD-1002 speaker is defective, I want a refund`

**Say:** "Delivered 20 days ago, but electronics have a 15-day window. The assistant rejects it, explains why, and mentions the manufacturer warranty."

**Run (S5 not found), new CLI session:**
1. `return order ORD-9999` (not found, asks again)
2. `ORD-1005` then `it's defective` (shows "not delivered yet")

**Say:** "These show the not-found path and the undelivered path. The assistant never pretends an order exists."

**Run tests:**

```bash
python3 -m pytest -q tests/test_assistant.py -k "policy or order_service or n1 or n2 or n6 or n7"
```

Say: "These cover the 15-day boundary, fee calculation, injected service errors on lookup and write, final-sale and perishable items, and already-returned items."

**Challenge and fix (say in your own words):**
- "After a return was created the order item was still marked as not returned, so the same item could be returned again in the same run. I added `mark_returned` in `OrderService` and a `DuplicateReturn` check in `ReturnService`. Test n10 now proves a second return is blocked."

---

## 12:00-15:30 - Member 4: Responses, interfaces and tests (`nlg.py`, `cli.py`, `api.py`, `tests/`, `scripts/`)

**Show on screen:** your commits, `nlg.py`, `api.py`, `tests/test_assistant.py`, `scripts/run_scenarios.py`, `README.md`.

**Say (contribution):**
- "I built the response generation, the CLI and the HTTP API, and the test suite. My commits are [link]."
- "`nlg.py` has the message templates. `api.py` is a FastAPI app with `POST /chat` and `GET /health`, keeping one dialogue state per `session_id`."

**Say (design decision):**
- "Responses are templates filled only with values from the policy engine and the services, such as amounts, dates and return IDs. I chose templates over free text generation so the assistant can never state a wrong refund amount or claim a return it did not create."

**Run the API (two terminals):**

Terminal A:

```bash
PYTHONPATH=src python3 -m uvicorn returns_assistant.api:app --port 8000
```

Terminal B:

```bash
curl -s localhost:8000/health
curl -s -X POST localhost:8000/chat -H 'content-type: application/json' \
  -d '{"session_id":"demo","message":"return ORD-1001 headphones, they are defective"}'
curl -s -X POST localhost:8000/chat -H 'content-type: application/json' \
  -d '{"session_id":"demo","message":"refund"}'
```

Say: "The second request uses the same session ID, so the state is remembered. The `state` field in the JSON shows the slots and what the bot is waiting for."

Stop the server with Ctrl+C.

**Run the full test suite and scenario script:**

```bash
python3 -m pytest -v
python3 scripts/run_scenarios.py | head -40
```

Say:
- "24 tests pass: 9 scenario tests, 10 negative or edge tests and 5 unit tests."
- "Negative tests include a service error on write with a successful retry, a malformed order ID, empty, gibberish and overlong input, an out-of-scope question like 'where is my package', and declining the confirmation."
- "The scenario script produces the five transcripts in `docs/transcripts.md` with a pinned date, so results are reproducible."

**Challenge and fix (say in your own words):**
- "In the first run, 'I need to return something' got the reply 'Sorry, I didn't quite get that', even though it is a valid request. I changed the dialogue check to treat messages with return words as understood, and I changed the wording so the ambiguous-item reply no longer repeats 'I found order'. I found both by reading the generated transcripts."

---

## 15:30-16:00 - Wrap-up (all four, one sentence each)

- Member 1: "Limitation: the NLU is rule-based, so unusual phrasing or typos can be missed."
- Member 2: "Limitation: one item per return request and in-memory sessions."
- Member 3: "Limitation: synthetic data, one sample policy, no lookup by phone number."
- Member 4: "Phase II plan: LLM-assisted extraction, retrieval over a longer policy document, an evaluation harness, security hardening and AgentOps. The repo is tagged `assignment-1` and the link is in the report."

---

## Quick reference

**Five use cases (must all be shown across the video):**

| ID | Shown by | Input to type |
|---|---|---|
| S1 Happy path, defective, refund | Intro | `Hi, I want to return the wireless headphones from order ORD-1001, they stopped working` / `refund` / `yes` |
| S2 Multi-turn, missing details | Member 1 | `I need to return something` / `ORD-1001` / `the phone case` / `it doesn't fit my phone` / `exchange` / `yes` |
| S3 Correction | Member 2 | `I want to return the phone case from ORD-1001, it's too small` / `refund` / `actually I'd rather exchange it` / `sorry, it's the headphones that are too small, not the case` / `refund please` / `yes` |
| S4 Outside return window | Member 3 | `Order ORD-1002 speaker is defective, I want a refund` |
| S5 Not found, ambiguous item | Member 3 (not found) and Member 1 or 4 (ambiguity, optional) | `return order ORD-9999` / `ORD-1001` / `the headphones and the case` / `the second one` |

Start a fresh CLI session (quit and restart) before each scenario, because return IDs and "already returned" state live in memory.

**Likely viva questions to prepare:**
- Why rules and templates and not an LLM? (Deterministic, testable, no invented data. LLM is Phase II.)
- Where is the confirmation enforced? (`_execute` is reachable only from the confirm state after a yes.)
- What happens if the write service fails? (`write_failed()` message, nothing is created, user can retry. Test n1.)
- How are corrections handled? (`_apply_slots` updates the slot, `_change_summary` reports it, `_advance` re-evaluates the policy.)
- How do you make runs reproducible? (`ASSISTANT_TODAY` pins the date, data is in JSON, Python 3.8, versions in `requirements.txt`.)
