"""Technician briefing: who to visit, and whether it is safe to set out.
Plain code on saved data, so nothing is invented."""

def action(job, visit):
    if job["reason"] == "Confirmed by reviewer":
        return "GO, safety hazard reported" if visit.get("urgent") else "GO"
    if visit.get("urgent"):
        return "URGENT: safety hazard — contact immediately"
    if visit.get("intent") == "do_not_call":
        return "CUSTOMER ASKED NOT TO CALL: office to decide"
    if job["status"] == "booked":
        return "GO"
    return "WAIT: confirm before leaving"

def build_briefing(schedule, results):
    visits = {r["id"]: r for r in results}
    lines = ["# Tomorrow's technician briefing"]
    tech = None
    for job in schedule:  # already sorted by technician and slot
        if job["technician"] != tech:
            tech = job["technician"]
            lines.append(f"\n## {tech}")
        v = visits.get(job["visit_id"], {})
        d = v.get("details") or {}
        lines.append(f"- **{job['slot']} {job['customer']}: {action(job, v)}**")
        if d.get("problem"):
            lines.append(f"  - Problem: {d['problem']}")
        if d.get("landmark"):
            lines.append(f"  - Address/Landmark: {d['landmark']}")
        if v.get("note"):
            lines.append(f"  - {v['note']}")
        if v.get("ticket"):
            lines.append(f"  - Open item: {v['ticket']}")
    return "\n".join(lines) + "\n"
