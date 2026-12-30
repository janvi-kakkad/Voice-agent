"""Demo the databases after run_demo.py:  python check_db.py"""
import os
import psycopg
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()
QUERY = """SELECT t.name, s.slot, c.name, s.status FROM schedule s
JOIN technicians t ON t.id = s.technician_id JOIN visits v ON v.id = s.visit_id
JOIN customers c ON c.id = v.customer_id
WHERE s.visit_date = CURRENT_DATE + 1 AND s.status <> 'cancelled'
ORDER BY t.name, s.slot"""

with psycopg.connect(os.environ["DATABASE_URL"]) as db:
    print("\n=== POSTGRESQL: TOMORROW'S SCHEDULE BY TECHNICIAN ===")
    print(f"  {'TECH':<7} {'SLOT':<12} {'CUSTOMER':<9} STATUS")
    print("  " + "-" * 42)
    for tech, slot, cust, status in db.execute(QUERY):
        print(f"  {tech:<7} {slot:<12} {cust:<9} {status.upper()}")

    print("\n=== POSTGRESQL: DOUBLE-BOOKING CHECK ===")
    try:
        with db.transaction():
            db.execute("INSERT INTO schedule (visit_id, technician_id, visit_date, slot) "
                       "SELECT 10, technician_id, visit_date, slot FROM schedule LIMIT 1")
        print("  [FAIL] Double booking was allowed")
    except psycopg.errors.UniqueViolation:
        print("  [OK] Blocked by unique index (one_job_per_slot)")

if os.getenv("MONGO_URL"):
    logs = MongoClient(os.environ["MONGO_URL"]).voice_agent.agent_logs
    print("\n=== MONGODB: CASES SENT TO A HUMAN ===")
    for d in logs.find({"route": "human"}, {"_id": 0}):
        print(f"  - Visit #{d['visit_id']:<2} | {d['customer']:<7} | {d['status']:<11} | {d['reason']}")
