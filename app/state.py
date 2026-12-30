"""Shared data that flows through the graph."""
import operator
from typing import Annotated, TypedDict

SLOTS = ["09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00"]


class State(TypedDict, total=False):
    visits: list        # tomorrow's booked visits (mock data)
    technicians: list
    waiting_list: list
    index: int          # which visit we are on
    current: dict       # the visit being processed
    results: Annotated[list, operator.add]  # one record per finished call
    human_decisions: dict
    schedule: list
    unplaced: list
