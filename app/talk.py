"""Prints the conversation and keeps it, so it can be saved as a transcript."""
_lines = []

def say(who, text):
    print(f"  {who}: {text}")
    _lines.append(f"{who}: {text}")

def take():
    lines = _lines.copy()
    _lines.clear()
    return lines
