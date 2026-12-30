"""PostgreSQL holds business records; MongoDB holds conversations and agent logs.
Each is skipped if its URL is not set. The demo resets both on every run."""
import os
from datetime import date, timedelta
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")

def persist(state):
    if os.getenv("DATABASE_URL"):
        save_postgres(state)
    if os.getenv("MONGO_URL"):
        save_mongo(state)

def save_postgres(state):
    import psycopg
    day = date.today() + timedelta(days=1)
    waiting = [{**w, "id": 100 + w["priority"]} for w in state["waiting_list"]]
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:  # one transaction
        db.execute(SCHEMA.read_text())
        techs = {name: db.execute("INSERT INTO technicians (name) VALUES (%s) RETURNING id",
                                  (name,)).fetchone()[0] for name in state["technicians"]}
        for p in state["results"] + waiting:
            db.execute("INSERT INTO customers (id, name, do_not_call) VALUES (%s,%s,%s)",
                       (p["id"], p["name"], p.get("intent") == "do_not_call"))
            db.execute("INSERT INTO visits VALUES (%s,%s,%s,%s,%s)",
                       (p["id"], p["id"], day, p["slot"], p.get("status", "waiting")))
        for w in waiting:
            db.execute("INSERT INTO waiting_list (customer_id, preferred_slot, priority) VALUES (%s,%s,%s)",
                       (w["id"], w["slot"], w["priority"]))
        for r in state["results"]:
            for response in r["log"]:
                db.execute("INSERT INTO call_responses (visit_id, response) VALUES (%s,%s)",
                           (r["id"], response))
        for s in state["schedule"]:
            db.execute("INSERT INTO schedule (visit_id, technician_id, visit_date, slot, status, reason) "
                       "VALUES (%s,%s,%s,%s,%s,%s)",
                       (s["visit_id"], techs[s["technician"]], day, s["slot"], s["status"], s["reason"]))

def save_mongo(state, client=None):
    from pymongo import MongoClient
    db = (client or MongoClient(os.environ["MONGO_URL"])).voice_agent
    for name in ("transcripts", "extractions", "agent_logs"):
        db[name].drop()
    for r in state["results"]:
        db.transcripts.insert_one({"visit_id": r["id"], "lines": r["transcript"]})
        if r.get("details"):
            db.extractions.insert_one({"visit_id": r["id"], **r["details"]})
        db.agent_logs.insert_one({
            "visit_id": r["id"], "customer": r["name"], "status": r["status"], "reason": r["reason"],
            "route": "human" if r["status"] == "needs_human" or r.get("ticket") else "auto"})
