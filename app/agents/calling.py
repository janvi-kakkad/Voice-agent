"""Calling agent: plain rules, no LLM."""
from app.rules import hazard, stop_request
from app.talk import say

MENU = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
CHOICES = {"1": "confirm", "2": "cancel", "3": "reschedule"}
REPLIES = {
    "confirm": "Thank you, your visit is confirmed.",
    "cancel": "Your visit is cancelled.",
    "reschedule": "Sure, let us find another time.",
}
MAX_ATTEMPTS = 3


def run_call(visit):
    replies = list(visit["replies"])
    log, answered = [], False
    for attempt in range(1, MAX_ATTEMPTS + 1):
        say("Agent", MENU)
        reply = replies.pop(0).strip() if replies else ""
        say("Customer", reply or "(no answer)")

        if hazard(reply):
            say("Agent", "If it is safe, switch off and unplug it. We are alerting our team.")
            return {**visit, "replies": [], "log": log + [reply], "intent": "unknown", "urgent": True,
                    "status": "needs_human", "reason": "Urgent: possible safety hazard"}
        if stop_request(reply):
            log.append("do_not_call")
            say("Agent", "Understood. We will not call you again.")
            return {**visit, "replies": [], "log": log, "intent": "do_not_call",
                    "status": "needs_human", "reason": "Asked us not to call again"}
        if reply in CHOICES:
            intent = CHOICES[reply]
            log.append(intent)
            say("Agent", REPLIES[intent])
            status = "cancelled" if intent == "cancel" else intent
            return {**visit, "replies": replies, "log": log, "intent": intent,
                    "status": status, "reason": f"Customer pressed {reply}"}
        if reply and not reply.isdigit():  # words instead of a key: do not guess
            say("Agent", "Let me transfer the call to our technician.")
            return {**visit, "replies": [], "log": log + [reply], "intent": "unknown",
                    "status": "needs_human", "reason": f"Said instead of pressing a key: {reply}"}
        answered = answered or bool(reply)
        log.append("wrong_key" if reply else "no_answer")

    reason = "Wrong key 3 times" if answered else "No answer after 3 attempts"
    return {**visit, "replies": replies, "log": log, "intent": "unknown",
            "status": "needs_human", "reason": reason}
