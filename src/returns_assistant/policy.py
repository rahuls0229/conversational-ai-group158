"""Deterministic returns-policy engine. All eligibility and money decisions live here."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

from .services import DATA_DIR

REFUND = "refund"
EXCHANGE = "exchange"

# Eligibility codes
ELIGIBLE = "ELIGIBLE"
NOT_DELIVERED = "NOT_DELIVERED"
ALREADY_RETURNED = "ALREADY_RETURNED"
FINAL_SALE = "FINAL_SALE"
NON_RETURNABLE_CATEGORY = "NON_RETURNABLE_CATEGORY"
WINDOW_EXPIRED = "WINDOW_EXPIRED"


@dataclass
class ResolutionOption:
    kind: str
    amount: float = 0.0          # refund amount (0 for exchange)
    deductions: float = 0.0
    note: str = ""


@dataclass
class Decision:
    code: str
    eligible: bool
    days_since_delivery: Optional[int] = None
    window_days: Optional[int] = None
    options: List[ResolutionOption] = field(default_factory=list)
    unavailable: Dict[str, str] = field(default_factory=dict)  # option kind -> why not
    hint: str = ""

    def option(self, kind: str) -> Optional[ResolutionOption]:
        return next((o for o in self.options if o.kind == kind), None)


class ReturnPolicy:
    def __init__(self, path: Optional[Path] = None):
        path = Path(path) if path else DATA_DIR / "policy.json"
        with open(path, encoding="utf-8") as f:
            self.rules = json.load(f)

    @property
    def reasons(self) -> dict:
        return self.rules["reasons"]

    def is_fault(self, reason: str) -> bool:
        return bool(self.reasons.get(reason, {}).get("fault"))

    def summary(self) -> List[str]:
        return list(self.rules["summary_lines"])

    def evaluate(self, order: dict, item: dict, reason: str, today: date) -> Decision:
        if order["status"] != "delivered" or not order.get("delivered_on"):
            return Decision(NOT_DELIVERED, False)
        if item["returned"]:
            return Decision(ALREADY_RETURNED, False)
        if item["final_sale"]:
            return Decision(FINAL_SALE, False)
        category = item["category"]
        if category in self.rules["non_returnable_categories"]:
            return Decision(NON_RETURNABLE_CATEGORY, False)

        delivered = datetime.strptime(order["delivered_on"], "%Y-%m-%d").date()
        days = (today - delivered).days
        window = self.rules["return_window_days"][category]
        if days > window:
            hint = ""
            if category == "electronics" and self.is_fault(reason):
                hint = self.rules["warranty_hint"]
            return Decision(WINDOW_EXPIRED, False, days, window, hint=hint)

        decision = Decision(ELIGIBLE, True, days, window)
        price = item["price"]
        fees = self.rules["fees"]
        if self.is_fault(reason):
            decision.options.append(ResolutionOption(
                REFUND, price, 0.0, "full refund, free pickup"))
        else:
            restock = round(price * fees["restocking_fee_pct"].get(category, 0) / 100.0, 2)
            deductions = restock + fees["return_shipping_fee"]
            decision.options.append(ResolutionOption(
                REFUND, max(price - deductions, 0.0), deductions,
                "after return shipping and restocking fees"))

        if item["exchange_in_stock"]:
            decision.options.append(ResolutionOption(EXCHANGE, 0.0, 0.0, "free exchange"))
        else:
            decision.unavailable[EXCHANGE] = "the replacement is currently out of stock"
        return decision
