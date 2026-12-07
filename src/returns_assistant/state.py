"""Dialogue state: everything the assistant remembers between turns."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

# What the assistant is currently waiting for from the user
AWAIT_ORDER = "order"
AWAIT_ITEM = "item"
AWAIT_REASON = "reason"
AWAIT_RESOLUTION = "resolution"
AWAIT_CONFIRM = "confirm"
AWAIT_CHANGE = "change"      # user declined the summary; waiting to hear what to change
AWAIT_NONE = "none"          # conversation finished or nothing pending


@dataclass
class DialogueState:
    order_id: Optional[str] = None
    order: Optional[dict] = None
    sku: Optional[str] = None
    reason: Optional[str] = None
    resolution: Optional[str] = None
    awaiting: str = AWAIT_ORDER
    return_id: Optional[str] = None
    history: List[Dict[str, str]] = field(default_factory=list)

    def reset_return(self) -> None:
        """Start a fresh return request but keep the chat history."""
        self.order_id = None
        self.order = None
        self.sku = None
        self.reason = None
        self.resolution = None
        self.awaiting = AWAIT_ORDER
        self.return_id = None

    @property
    def item(self) -> Optional[dict]:
        if not self.order or not self.sku:
            return None
        return next((i for i in self.order["items"] if i["sku"] == self.sku), None)

    def slots(self) -> dict:
        return {"order_id": self.order_id, "sku": self.sku,
                "reason": self.reason, "resolution": self.resolution}

    def to_dict(self) -> dict:
        return {"slots": self.slots(), "awaiting": self.awaiting,
                "return_id": self.return_id, "turns": len(self.history) // 2}
