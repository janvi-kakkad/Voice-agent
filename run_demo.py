"""python run_demo.py            all visits
python run_demo.py --review   you decide each human case"""
import json
import sys
from pathlib import Path

from dotenv import load_dotenv
from langgraph.types import Command

from app.briefing import build_briefing
from app.graph import build_graph

load_dotenv()
data = json.loads(Path("data/mock_data.json").read_text(encoding="utf-8"))
graph = build_graph()
config = {"configurable": {"thread_id": "tomorrow"}, "recursion_limit": 200}
print("=" * 68)
print("  VOICE AI AGENT — TOMORROW'S REPAIR VISIT CONFIRMATION DEMO")
print("=" * 68)

result = graph.invoke(data, config)

if "__interrupt__" in result:
    decisions = {"reviewed": True}  # resume value must not be empty
    print("\n" + "=" * 68)
    print("  HUMAN REVIEW QUEUE (urgent first)")
    print("=" * 68)
    for item in result["__interrupt__"][0].value:
        tag = "[URGENT]" if item.get("urgent") else "[REVIEW]"
        print(f"  {tag} Visit #{item['id']:<2} | {item['name']:<7} | {item['ticket'] or item['reason']}")
        if "--review" in sys.argv:
            choice = "?"
            while choice not in ("confirm", "cancel", ""):
                choice = input("           -> Type 'confirm', 'cancel', or Enter to hold: ").strip().lower()
            decisions[str(item["id"])] = choice or "hold"
    result = graph.invoke(Command(resume=decisions), config)

counts = {}
for s in result["schedule"]:
    counts[s["status"]] = counts.get(s["status"], 0) + 1
cancelled = sum(1 for r in result["results"] if r["status"] == "cancelled")

print("\n" + "=" * 68)
print("  TOMORROW'S TECHNICIAN SCHEDULE")
print(f"  Summary: {counts.get('booked', 0)} booked | {counts.get('held', 0)} held | "
      f"{counts.get('tentative', 0)} waitlist | {cancelled} cancelled")
print("=" * 68)
print(f"  {'TECH':<7} {'SLOT':<12} {'CUSTOMER':<9} {'STATUS':<10} REASON")
print("  " + "-" * 64)
tech = None
for s in result["schedule"]:
    if tech and s["technician"] != tech:
        print("  " + "-" * 64)
    tech = s["technician"]
    print(f"  {s['technician']:<7} {s['slot']:<12} {s['customer']:<9} {s['status'].upper():<10} {s['reason']}")

if result["unplaced"]:
    print("\n  WAITING LIST — NOT PLACED")
    print("  " + "-" * 64)
    for u in result["unplaced"]:
        print(f"  - {u['customer']:<8} ({u['slot']}): {u['reason']}")

Path("docs/technician_briefing.md").write_text(
    build_briefing(result["schedule"], result["results"]), encoding="utf-8")
print("\n[OK] Technician briefing saved to docs/technician_briefing.md")
