"""Safety, consent and off-script rules. Plain code, checked on every reply."""
import re

def _has(text, pattern):
    return bool(re.search(pattern, text.lower()))

def hazard(text):  # deliberately cautious: a false alarm is better than a missed one
    return _has(text, r"burn|smok|spark|shock|gas (leak|smell)|smell of gas|\bfire\b|flame|"
                      r"short circuit|jalne|jal raha|dhuan|dhua\b|\baag\b|current lag|धुआं|जलने|आग")

def stop_request(text):
    return _has(text, r"(do not|don't|dont|stop) (call|phone)|stop calling|call (mat|na) |"
                      r"(call|phone) mat|remove my number")

def off_script(text):
    """Requests this agent has no authority to decide."""
    return _has(text, r"discount|refund|complain|manager|human|(talk|speak) (to|with)|"
                      r"(another|different) technician|next week|day after|parso|monday|tuesday|"
                      r"wednesday|thursday|friday|saturday|sunday|\bnight\b|\braat\b|\b([7-9]|10|11) ?pm\b")

def cancel_request(text):
    return (_has(text, r"\bcancel\b") and not text.strip().endswith("?")
            and not _has(text, r"(don't|dont|do not|not) cancel|cancel (mat|nahi)"))

def is_yes(text):
    words = set(re.findall(r"\w+", text.lower()))
    return bool(words & {"yes", "ok", "okay", "haan", "ha"}) and not words & {"no", "not", "nahi"}
