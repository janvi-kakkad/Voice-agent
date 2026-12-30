"""Gemini call through LangChain, with structured output."""
import os
from functools import lru_cache
from typing import Literal, Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

from app.state import SLOTS

PROMPT = """You read one reply from a home appliance repair customer.
The reply may be in English, Hindi or a mix. Extract only what was said.
Never guess: use null or false when it is not there.
Write problem and landmark in English.
Keep problem concise: only the appliance issue, without landmark or time.
Slots: 09:00-11:00, 11:00-13:00, 14:00-16:00, 16:00-18:00.
"After lunch" means 14:00-16:00. "Evening" means 16:00-18:00.

Customer reply: {text}"""


class Extraction(BaseModel):
    problem: Optional[str] = Field(None, description="What is wrong with the appliance")
    landmark: Optional[str] = Field(None, description="Address landmark")
    slot: Optional[Literal[tuple(SLOTS)]] = Field(None, description="Preferred time slot")
    urgent: bool = Field(False, description="Possible safety hazard")
    not_home: bool = Field(False, description="Customer will not be home")
    unsure: bool = Field(False, description="Customer is hesitant or vague, e.g. maybe")
    question: bool = Field(False, description="Customer is asking an FAQ, price, or policy question "
        "(not just asking if a time slot works)")
    other_request: bool = Field(False, description="Wants something beyond confirming, cancelling "
        "or choosing a slot tomorrow: discount, refund, complaint, another day, a specific person")


@lru_cache
def chat():
    name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    return ChatGoogleGenerativeAI(model=name, max_retries=2, timeout=30)


def model():
    return chat().with_structured_output(Extraction, method="json_schema")


def llm_extract(text):
    return model().invoke(PROMPT.format(text=text)).model_dump()
