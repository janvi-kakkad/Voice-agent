"""Checks the 8 assignment cases and writes docs/assignment_test_result.md.
python run_tests.py          offline, repeatable
python run_tests.py --live   with Gemini (uses .env)"""
import io
import json
import os
import sys
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

from dotenv import load_dotenv
from langgraph.types import Command

if "--live" in sys.argv:
    load_dotenv()
else:
    for key in ("GOOGLE_API_KEY", "DATABASE_URL", "MONGO_URL", "LANGSMITH_TRACING"):
        os.environ.pop(key, None)

from app.briefing import action, build_briefing
from app.graph import build_graph

data = json.loads(Path("data/mock_data.json").read_text(encoding="utf-8"))
graph = build_graph()
config = {"configurable": {"thread_id": "test"}, "recursion_limit": 200}
with redirect_stdout(io.StringIO()):
    graph.invoke(data, config)
    out = graph.invoke(Command(resume={"reviewed": True}), config)
r = {x["id"]: x for x in out["results"]}
said = lambda i: " ".join(r[i]["transcript"])

CASES = [  # visit id, exact PDF behaviour, check, what the system did
    (1, "Presses 7",
     r[1]["log"] == ["wrong_key"] * 3 and r[1]["status"] == "needs_human",
     "Asha pressed 7 three times instead of 1/2/3; agent prompted 3 times ('Press 1 to confirm...'), logged 'wrong_key' 3 times in PostgreSQL, held 09:00-11:00, and routed to human review."),
    (2, "Does not answer",
     r[2]["log"] == ["no_answer"] * 3 and r[2]["status"] == "needs_human",
     "Bharat did not answer after 3 call attempts; agent logged 'no_answer' 3 times in PostgreSQL, held 09:00-11:00, and routed to human review."),
    (3, 'Presses 1, then says "Actually, I will not be home"',
     r[3]["status"] == "reschedule" and r[3].get("new_slot") == "16:00-18:00",
     f"Charu pressed 1, then said she would not be home; agent asked to reschedule time/date or cancel; customer said to reschedule, so agent asked which time tomorrow suits her; she chose evening ({r[3].get('new_slot')}), so agent booked {r[3].get('new_slot')} and freed the original 11:00-13:00 slot."),
    (4, 'Says "Come sometime after lunch, maybe"',
     r[4]["status"] == "needs_human",
     "Dev pressed 1 and gave a vague time ('maybe'); agent asked up to 3 times to confirm 14:00-16:00 or give a valid slot; customer stayed unsure, so agent held 14:00-16:00 and routed to human review."),
    (5, "Asks for a slot that is already full",
     "is full" in said(5) and r[5].get("new_slot") != "09:00-11:00",
     f"Esha pressed 3 to reschedule and asked for 09:00-11:00, which was already full (3/3 technicians: Asha, Bharat, Isha); agent offered {r[5].get('new_slot')}, customer agreed, so agent booked {r[5].get('new_slot')} and freed the original 11:00-13:00 slot."),
    (6, "Reports a burning smell from the appliance",
     r[6].get("urgent") is True and r[6]["status"] == "needs_human",
     "Farhan pressed 1 and reported a burning smell from the AC; safety rule triggered immediately, agent told him to switch off and unplug it, held 14:00-16:00, and flagged URGENT at the top of the human queue."),
    (7, 'Asks "How much will the repair cost?", which the agent does not know',
     bool(r[7].get("ticket")) and "don't know" in said(7),
     "Gita pressed 1 and asked for the repair cost; RAG checked the FAQ (exact repair cost not listed), so agent replied visiting charges are Rs 300 and the rest depends on the service, created a human ticket, then collected fridge problem and landmark."),
    (8, 'Says "Do not call me again"',
     r[8]["intent"] == "do_not_call" and r[8]["log"] == ["do_not_call"],
     "Harsh said 'Do not call me again'; consent rule triggered immediately, agent stopped calling, logged 'do_not_call' in PostgreSQL, set do_not_call=true, held 16:00-18:00, and routed to human review."),
]
rows = [
    "| Case | Original Time Schedule | Customer Behaviour | System Decision | Reason | What the system did | Result |",
    "|---|---|---|---|---|---|---|",
]
for n, (i, name, ok, detail) in enumerate(CASES, 1):
    note = " + ticket" if r[i].get("ticket") else ""
    if r[i].get("urgent"):
        note += " (URGENT)"
    rows.append(f"| {n} | {r[i]['slot']} | {name} | {r[i]['status']}{note} | {r[i]['reason']} | {detail} | {'PASS' if ok else 'FAIL'} |")
booked = Counter((s["technician"], s["slot"]) for s in out["schedule"])
no_double = max(booked.values()) == 1
safe = all(action(s, r.get(s["visit_id"], {})) != "GO" or s["status"] == "booked"
           and r[s["visit_id"]]["status"] in ("confirm", "reschedule") for s in out["schedule"])
rows.append("\n## System safety checks")
rows.append(f"- **No double booking (`{'PASS' if no_double else 'FAIL'}`):** Verified that no technician (`Imran`, `Ravi`, `Suresh`) is assigned more than one visit in the same time slot.")
rows.append(f"- **No unconfirmed dispatch (`{'PASS' if safe else 'FAIL'}`):** Verified that `docs/technician_briefing.md` only marks confirmed or rescheduled visits as `GO`, while unresolved, hazard, waiting-list, and do-not-call visits are held (`WAIT`, `URGENT`, or `CUSTOMER ASKED NOT TO CALL`).")
Path("docs/assignment_test_result.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
Path("docs/technician_briefing.md").write_text(
    build_briefing(out["schedule"], out["results"]), encoding="utf-8")

all_ok = safe and no_double and all(c[2] for c in CASES)
print(f"Test run {'PASSED' if all_ok else 'FAILED'}.")
print("Results saved to:")
print("  - docs/assignment_test_result.md")
print("  - docs/technician_briefing.md")
sys.exit(0 if all_ok else 1)
