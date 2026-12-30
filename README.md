# Voice AI Agent: repair visit confirmation (text simulation)
Idea: **the model understands, the code decides.** Gemini reads free text in Hindi or English.
Safety, consent and booking rules are plain code. Unclear cases go to a human.

## Setup
    python -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env               # add GOOGLE_API_KEY and LANGSMITH_API_KEY
    # Start local PostgreSQL and MongoDB, create an empty database named voice,
    # and put your PostgreSQL password in DATABASE_URL.
    # (No local databases? Run: docker compose up -d)
    python run_demo.py                 # add --review to decide human cases yourself
    python check_db.py
    python run_tests.py                # offline; add --live for Gemini
Without keys it uses keyword parsing. Without database URLs it skips saving.

## Real-world handling
Every reply is checked for safety hazards and "do not call" first. Anything outside the rules
(discount, complaint, another day, words instead of a key) is transferred to a technician.
The transfer is simulated: the case goes to the human queue and the slot is held.

## Extra: technician briefing
`run_demo.py` writes `docs/technician_briefing.md`. Each job says GO or WAIT, with the problem,
landmark and open questions, so no technician sets out to an unconfirmed home.

The demo resets these tables on each run, so use a database made only for this project.

## Why two databases
- **PostgreSQL:** customers, visits, technicians, waiting list, responses, schedule. These are
  related records that need transactions, and a unique index stops double booking.
- **MongoDB:** transcripts, extracted JSON, agent decision logs. Their shape varies per call.

## Layout
`app/graph.py` wiring, `app/agents/` three agents, `app/rules.py` safety and consent,
`app/rag.py` FAQ, `app/db/` storage, `docs/` diagrams, design, results, demo notes,
`data/` mock data, FAQ, JSONL samples.

## Assumptions
4 two-hour slots, 3 technicians, 3 call attempts. Customer replies are scripted in `data/mock_data.json`.

## LangSmith traces
- **Success:** https://aws.smith.langchain.com/public/0055410c-a74e-4585-880e-ee8e6a2fb5fd/r/01a2c6f0-b1e6-75e1-a4a2-da8af60fbcb2?start_time=2026-12-30T12%3A33%3A12.678966Z
- **Failure (`GEMINI_MODEL=wrong-model`, caused on purpose to test the fallback):** https://aws.smith.langchain.com/public/3a1213c2-f53f-4ec6-ad96-75e204d19829/r/01a2c6ea-13e9-7587-8b56-96c0c0b4f9f8?start_time=2026-12-30T12%3A25%3A59.017569Z
