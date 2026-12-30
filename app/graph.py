"""LangGraph wiring: the three agents, routing and the human handoff."""
from collections import Counter

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.calling import run_call
from app.agents.decision import build_schedule
from app.agents.detail import run_details
from app.db.store import persist
from app.state import State
from app.talk import take


# ---------- nodes ----------
def load_visit(state: State):
    visit = state["visits"][state.get("index", 0)]
    take()  # start a clean transcript
    print(f"\n--- Visit {visit['id']}: {visit['name']} ({visit['slot']}) ---")
    return {"current": visit}


def calling_agent(state: State):
    visit = state["current"]
    if visit.get("do_not_call"):
        return {"current": {**visit, "log": ["skipped"], "status": "needs_human",
                            "reason": "On do-not-call list"}}
    return {"current": run_call(visit)}


def detail_agent(state: State):
    # Slots in use = original bookings, adjusted by cancels and moves so far.
    booked = Counter(v["slot"] for v in state["visits"])
    for r in state.get("results", []):
        if r["status"] in ("cancelled", "reschedule"):
            booked[r["slot"]] -= 1
        if r["status"] == "reschedule":
            booked[r["new_slot"]] += 1
    return {"current": run_details(state["current"], booked, len(state["technicians"]))}


def save_result(state: State):
    r = state["current"]
    print(f"  => {r['status']}: {r['reason']}")
    return {"results": [{**r, "transcript": take()}], "index": state.get("index", 0) + 1}


def human_review(state: State):
    """Pauses the graph until a person replies. Keep side effects out of here:
    on resume, LangGraph runs this node again from the top."""
    queue = [{"id": r["id"], "name": r["name"], "reason": r["reason"],
              "urgent": r.get("urgent", False), "ticket": r.get("ticket")}
             for r in state["results"]
             if r["status"] == "needs_human" or r.get("ticket")]
    queue.sort(key=lambda q: not q["urgent"])
    decisions = interrupt(queue) if queue else {}
    return {"human_decisions": decisions}


def decision_agent(state: State):
    schedule, unplaced = build_schedule(state["results"], state["technicians"],
                                        state["waiting_list"], state["human_decisions"])
    return {"schedule": schedule, "unplaced": unplaced}


def save_to_db(state: State):
    persist(state)
    return {}


# ---------- routing ----------
def after_call(state: State):
    return "details" if state["current"]["status"] in ("confirm", "reschedule") else "save"


def after_save(state: State):
    return "next" if state["index"] < len(state["visits"]) else "done"


def build_graph():
    g = StateGraph(State)
    g.add_node("load_visit", load_visit)
    g.add_node("calling_agent", calling_agent)
    g.add_node("detail_agent", detail_agent)
    g.add_node("save_result", save_result)
    g.add_node("human_review", human_review)
    g.add_node("decision_agent", decision_agent)

    g.add_node("save_to_db", save_to_db)

    g.add_edge(START, "load_visit")
    g.add_edge("load_visit", "calling_agent")
    g.add_conditional_edges("calling_agent", after_call,
                            {"details": "detail_agent", "save": "save_result"})
    g.add_edge("detail_agent", "save_result")
    g.add_conditional_edges("save_result", after_save,
                            {"next": "load_visit", "done": "human_review"})
    g.add_edge("human_review", "decision_agent")
    g.add_edge("decision_agent", "save_to_db")
    g.add_edge("save_to_db", END)
    return g.compile(checkpointer=InMemorySaver())
