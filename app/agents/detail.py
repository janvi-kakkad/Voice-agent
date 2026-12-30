"""Detail agent: Gemini extracts the details, code makes the decisions.
Without GOOGLE_API_KEY it falls back to keyword parsing (offline testing)."""
import os
import re

from app import rag
from app.llm import llm_extract
from app.rules import cancel_request, hazard, is_yes, off_script, stop_request
from app.state import SLOTS
from app.talk import say

NOT_HOME = ("not be home", "won't be home", "ghar pe nahi", "घर पर नहीं", "घर पे नहीं", "घर पर कोई नहीं")
UNSURE = ("maybe", "not sure", "shayad", "शायद", "पक्का नहीं", "पता नहीं")
TIMES = {"9 to 11": SLOTS[0], "9 से 11": SLOTS[0], "सुबह": SLOTS[0],
         "11 to 1": SLOTS[1], "11 से 1": SLOTS[1],
         "after lunch": SLOTS[2], "दोपहर के बाद": SLOTS[2], "2 to 4": SLOTS[2], "2 से 4": SLOTS[2],
         "evening": SLOTS[3], "4 to 6": SLOTS[3], "4 से 6": SLOTS[3], "शाम": SLOTS[3]}
APPLIANCE = r"\b(ac|fridge|washing|geyser|microwave|cooling|heating|leak\w*|not working)\b|गीज़र|एसी|फ्रिज|वाशिंग|माइक्रोवेव|गरम|ठंडा|लीक|खराब|बंद|चल नहीं"
TRANSFER = "Let me transfer the call to our technician."
FLAGS = ("urgent", "unsure", "not_home", "other_request")


class Escalate(Exception):
    """Stops the normal flow from any point in the call."""
    def __init__(self, kind, reason):
        self.kind, self.reason = kind, reason


def keyword_extract(text):
    low = text.lower()
    landmark = (re.search(r"\b(near|opposite|behind)\b[^,.]*", text, re.I)
                or re.search(r"[^,।]+?\sके\s(?:पास|पीछे|सामने)", text))
    problem = None
    if re.search(APPLIANCE, low):
        problem = re.split(r",|\b(?:near|opposite|behind)\b", text, maxsplit=1, flags=re.I)[0].strip() or text
    slot = next((s for key, s in TIMES.items() if key in low), None)
    is_time_question = bool(slot and re.search(r"^\s*(can|could|will|would) you come\b", low))
    return {
        "problem": problem,
        "landmark": landmark.group(0).strip() if landmark else None,
        "slot": slot,
        "urgent": hazard(text),
        "not_home": any(w in low for w in NOT_HOME),
        "unsure": any(w in low for w in UNSURE),
        "question": low.strip().endswith("?") and not is_time_question,
        "other_request": off_script(text),
    }


def extract(text):
    rules = keyword_extract(text)
    if not text or not os.getenv("GOOGLE_API_KEY"):
        return {**rules, "text": text}
    try:
        info = llm_extract(text)
    except Exception as error:  # quota, network or invalid output
        print(f"  [model error] {type(error).__name__}: {error}")
        return {**rules, "text": text, "error": True}
    # Keyword rules are added on top of the model, never removed by it.
    return {**info, "text": text, **{k: info[k] or rules[k] for k in FLAGS}}


def merge(old, new):
    """Keep what was already said; add what is new."""
    out = {**old, **{k: v for k, v in new.items() if v}}
    out["text"] = " | ".join(t for t in (old["text"], new["text"]) if t)
    return out


def run_details(visit, booked, capacity):
    """booked = {slot: number of jobs}, capacity = number of technicians."""
    v = {**visit, "log": visit["log"].copy()}
    replies = v["replies"]

    def ask(prompt):
        """Every customer reply passes through here, so no check can be skipped."""
        say("Agent", prompt)
        reply = replies.pop(0).strip() if replies else ""
        say("Customer", reply or "(silence)")
        v["log"].append(reply or "no_answer")
        if hazard(reply):
            raise Escalate("urgent", "Urgent: possible safety hazard")
        if stop_request(reply):
            raise Escalate("stop", "Asked us not to call again")
        if not reply:
            raise Escalate("silent", "Stopped responding during the call")
        if cancel_request(reply):
            raise Escalate("cancel", "Customer asked to cancel")
        return reply

    def listen(prompt):
        info = extract(ask(prompt))
        v["details"] = merge(v["details"], info) if "details" in v else info
        if info["urgent"]:
            raise Escalate("urgent", "Urgent: possible safety hazard")
        if info.get("error"):
            raise Escalate("transfer", "Model call failed; needs manual follow-up")
        if info["other_request"]:
            raise Escalate("transfer", f"Request outside the rules: {info['text']}")
        is_pure_time_q = bool(info["slot"] and re.search(r"^\s*(can|could|will|would) you come\b[^?]*\?\s*$", info["text"], re.I))
        if info["question"] and not is_pure_time_q:
            answer = rag.answer(info["text"])
            if answer:
                say("Agent", answer)
            else:
                say("Agent", "I don't know that—visiting charges are Rs 300 and the rest depends on the "
                             "service. If you need further info, our technician will call you about it.")
                v["ticket"] = f"Unanswered question: {info['text']}"
        return info

    def complete():
        """Ask for any missing details (problem, address/landmark, preferred time) until all 3 are filled."""
        labels = {"problem": "problem", "landmark": "address/landmark", "slot": "preferred time"}
        for _ in range(3):
            missing = [labels[k] for k in ("problem", "landmark", "slot") if not v["details"].get(k)]
            if not missing:
                break
            asked = ", ".join(missing[:-1]) + f" and {missing[-1]}" if len(missing) > 1 else missing[0]
            listen(f"Please tell me the {asked}.")

    def book(wanted):
        if wanted and wanted != v["slot"]:
            if booked.get(wanted, 0) >= capacity:
                free = next((s for s in SLOTS if s != v["slot"] and booked.get(s, 0) < capacity), None)
                if not free or not is_yes(ask(f"{wanted} is full. Is {free} ok?")):
                    raise Escalate("transfer", f"Requested slot {wanted} is full")
                wanted = free
            v.update(status="reschedule", new_slot=wanted, reason=f"Moved to {wanted}")
        elif wanted == v["slot"] and v["status"] == "reschedule":
            v.update(status="confirm", reason=f"Kept original slot {wanted}")
        elif v["intent"] == "reschedule" and not wanted:
            raise Escalate("transfer", "Wants to reschedule but gave no new time")

    try:
        info = listen("Please tell the problem, an address/landmark and your preferred time.")
        if info["not_home"]:
            choice = ask("Do you want to reschedule the time or date, or would you like to cancel?")
            if "date" in choice.lower() or "तारीख" in choice or "दिन" in choice or off_script(choice):
                raise Escalate("transfer", "Wants to reschedule to another date")
            if ("reschedule" not in choice.lower() and "time" not in choice.lower()
                    and "समय" not in choice and "टाइम" not in choice and "बदल" not in choice and not is_yes(choice)):
                raise Escalate("transfer", "Will not be home; next step unclear")
            v["intent"] = "reschedule"
            slot = extract(choice).get("slot") or listen("Which time tomorrow suits you? (9-11, 11-1, 2-4, or 4-6)")["slot"]
            book(slot)
            complete()
        elif info["unsure"]:
            offer = info["slot"] or v["slot"]
            confirmed = False
            for attempt in range(3):
                prompt = (f"Shall I book {offer}? Say yes or no." if attempt == 0
                          else f"Please say a valid time slot (9-11, 11-1, 2-4, 4-6) or say yes to {offer}.")
                reply = ask(prompt)
                if is_yes(reply):
                    confirmed = True
                    break
                if any(w in reply.lower() for w in UNSURE) or reply.strip().lower() in ("no", "nahi"):
                    continue
                parsed = extract(reply)
                if parsed.get("slot") and not parsed.get("unsure"):
                    offer = parsed["slot"]
                    confirmed = True
                    break
            if not confirmed:
                raise Escalate("transfer", "Time preference unclear")
            book(offer)
            complete()
        else:
            complete()
            book(v["details"]["slot"])
    except Escalate as e:
        if e.kind == "cancel":
            say("Agent", "Your visit is cancelled.")
            v.update(status="cancelled", reason=e.reason)
            return v
        if e.kind == "urgent":
            v["urgent"] = True
            say("Agent", f"If it is safe, switch off and unplug it. {TRANSFER}")
        elif e.kind == "stop":
            v["intent"] = "do_not_call"
            say("Agent", "Understood. We will not call you again.")
        elif e.kind == "silent":
            say("Agent", "We will call you back.")
        else:
            say("Agent", TRANSFER)
        v.update(status="needs_human", reason=e.reason)
        return v

    missing = [k for k in ("problem", "landmark") if not v["details"].get(k)]
    if missing:
        v["note"] = f"Ask on arrival or by phone: {' and '.join(missing)}"
    return v
