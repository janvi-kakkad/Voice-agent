"""Decision agent: builds the schedule with fixed rules."""


def build_schedule(results, technicians, waiting_list, human_decisions):
    schedule, unplaced, taken = [], [], set()

    def book(person, slot, status, reason):
        for tech in technicians:
            if (tech, slot) not in taken:
                taken.add((tech, slot))
                schedule.append({"technician": tech, "slot": slot, "customer": person["name"],
                                 "status": status, "reason": reason,
                                 "visit_id": person.get("id", 100 + person.get("priority", 0))})
                return True
        return False

    active = [r for r in results
              if r["status"] != "cancelled" and human_decisions.get(str(r["id"])) != "cancel"]

    active = [{**r, "status": "confirm", "reason": "Confirmed by reviewer"}
              if r["status"] == "needs_human" and human_decisions.get(str(r["id"])) == "confirm"
              else r for r in active]

    # 1. Everyone keeping their original slot (confirmed, or held for a human).
    for r in active:
        if r["status"] != "reschedule":
            status = "held" if r["status"] == "needs_human" else "booked"
            book(r, r["slot"], status, r["reason"])

    # 2. Reschedules. If the new slot filled up meanwhile, keep the old one for a human.
    for r in active:
        if r["status"] == "reschedule" and not book(r, r["new_slot"], "booked", r["reason"]):
            book(r, r["slot"], "held", f"{r['new_slot']} filled up; needs a human")

    # 3. Waiting list fills what is left, highest priority first.
    for w in sorted(waiting_list, key=lambda w: w["priority"]):
        if not book(w, w["slot"], "tentative", "From waiting list; call to confirm"):
            unplaced.append({"customer": w["name"], "slot": w["slot"],
                             "reason": "No free technician in this slot; stays on waiting list"})

    return sorted(schedule, key=lambda s: (s["technician"], s["slot"])), unplaced
