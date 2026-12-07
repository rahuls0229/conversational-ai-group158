"""Returns and Refund Assistant (Conversational AI, Assignment 1 - Group 158)."""
import os
from datetime import date, datetime
from typing import Optional

from .dialogue import ReturnsAssistant
from .state import DialogueState

__all__ = ["ReturnsAssistant", "DialogueState", "build_assistant"]


def build_assistant(today: Optional[date] = None) -> ReturnsAssistant:
    """Create an assistant; ASSISTANT_TODAY=YYYY-MM-DD pins the policy date for reproducible runs."""
    if today is None and os.environ.get("ASSISTANT_TODAY"):
        today = datetime.strptime(os.environ["ASSISTANT_TODAY"], "%Y-%m-%d").date()
    return ReturnsAssistant(today=today)
