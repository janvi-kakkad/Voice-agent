# Voice AI Agent — Repair Visit Confirmation System

## Problem Statement
A home appliance repair service has **10 visits** booked for tomorrow, **3 technicians**, and a **waiting list of 4 customers**. Sending technicians to unconfirmed, locked, or unsafe homes wastes time and capacity.

This system automates tomorrow's confirmation calls using a **LangGraph** multi-agent workflow:
1. **Calling Agent** (`app/agents/calling.py`): Calls each customer with `"Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."`, handles retries (up to 3 attempts), and logs every response (`confirm`, `cancel`, `reschedule`, `wrong_key`, `no_answer`, `do_not_call`).
2. **Detail Agent** (`app/agents/detail.py`): Follows up with confirmed/rescheduled customers in **English or Hindi** to collect the **appliance problem**, **address/landmark**, and **preferred time slot** as structured JSON (`app/llm.py`), answers FAQ/pricing questions via **RAG** (`app/rag.py`, `data/faq.md`), and escalates unknown questions, hazards, or unclear cases to a human.
3. **Decision Agent** (`app/agents/decision.py`): Pauses for human review (`interrupt()`), then builds tomorrow's technician schedule with a one-line reason per choice, filling freed slots from the waiting list without double booking.

> **Design principle:** *The model understands; the code decides.* Gemini extracts structured details from free text, while plain Python rules (`app/rules.py`) enforce safety hazards, do-not-call consent, and booking constraints.

---

## Setup

A ready-to-use `.env.example` file is already included in the repository—just copy it to `.env` and fill in the required details (`GOOGLE_API_KEY`, `LANGSMITH_API_KEY`, `DATABASE_URL`, `MONGO_URL`) to run the project:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Fill in your API keys and database URLs
```

Start PostgreSQL (with an empty database named `voice`) and MongoDB locally, or use Docker:
```bash
docker compose up -d
```

---

## How to Run & Generated Outputs

### 1. Run the 8 Assignment Test Cases
```bash
python run_tests.py          # Offline (fast, keyword fallback, no API/DB needed)
python run_tests.py --live   # Live (uses Gemini, RAG embeddings, LangSmith, and DBs)
```
**Creates / updates:**
- `docs/assignment_test_result.md` — Results table for all 8 PDF test cases + system safety checks (no double booking, no unconfirmed dispatch).
- `docs/technician_briefing.md` — Per-technician `GO` / `WAIT` / `URGENT` / `CUSTOMER ASKED NOT TO CALL` dispatch sheet.

### 2. Run the Full Demo
```bash
python run_demo.py           # Runs all 10 visits automatically and saves to PostgreSQL & MongoDB
python run_demo.py --review  # Same, but pauses at the Human Review Queue for your input
```
**Creates / updates:**
- **PostgreSQL & MongoDB** — Resets and populates all tables/collections for the demo run (use a dedicated database for this project).
- `docs/technician_briefing.md` — Updated with the final schedule and any `--review` decisions.

### 3. Verify Databases & Double-Booking Protection
```bash
python check_db.py
```
- Runs the SQL query listing tomorrow's schedule by technician.
- Attempts to insert a duplicate `(technician_id, visit_date, slot)` and confirms PostgreSQL blocks it (`UniqueViolation`).
- Queries MongoDB `voice_agent.agent_logs` for all cases routed to a human (`{"route": "human"}`).

---

## Why Two Databases?
- **PostgreSQL** (`customers`, `visits`, `technicians`, `waiting_list`, `call_responses`, `schedule`): Stores structured relational records that require transactions and a unique index (`one_job_per_slot`) to guarantee a technician cannot be double-booked.
- **MongoDB** (`transcripts`, `extractions`, `agent_logs`): Stores variable-shape call transcripts, extracted JSON payloads, and agent decision logs.

---

## Docs & Deliverables
- **Flow Diagram:** [docs/flow.png](docs/flow.png)
- **Integration Design (1-page):** [docs/integration_design.pdf](docs/integration_design.pdf)
- **Test Results (8 assignment cases):** [docs/assignment_test_result.md](docs/assignment_test_result.md)
- **Technician Briefing:** [docs/technician_briefing.md](docs/technician_briefing.md)
- **Fine-Tuning JSONL Samples (10 Hindi/English examples):** [data/samples.jsonl](data/samples.jsonl)
- **FAQ & Price List:** [data/faq.md](data/faq.md)

## LangSmith Traces
- **Success:** https://aws.smith.langchain.com/public/0055410c-a74e-4585-880e-ee8e6a2fb5fd/r/01a2c6f0-b1e6-75e1-a4a2-da8af60fbcb2?start_time=2026-12-30T12%3A33%3A12.678966Z
- **Failure (`GEMINI_MODEL=wrong-model`, caused on purpose to test the fallback):** https://aws.smith.langchain.com/public/3a1213c2-f53f-4ec6-ad96-75e204d19829/r/01a2c6ea-13e9-7587-8b56-96c0c0b4f9f8?start_time=2026-12-30T12%3A25%3A59.017569Z

## Assumptions
- 4 two-hour slots (`09:00-11:00`, `11:00-13:00`, `14:00-16:00`, `16:00-18:00`), 3 technicians, up to 3 call attempts.
- Text simulation using scripted customer replies in [data/mock_data.json](data/mock_data.json).
