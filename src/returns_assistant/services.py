"""Mock back-end services: order lookup (read) and return creation (write)."""
from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class ServiceError(Exception):
    """The mock back end is unavailable or failed."""


class OrderNotFound(Exception):
    pass


class DuplicateReturn(Exception):
    pass


@dataclass
class ReturnRecord:
    return_id: str
    order_id: str
    sku: str
    item_name: str
    reason: str
    resolution: str
    refund_amount: float
    created_on: str
    pickup_date: str
    status: str = "PICKUP_SCHEDULED"

    def to_dict(self) -> dict:
        return asdict(self)


class OrderService:
    """Read-only order lookup backed by data/orders.json."""

    def __init__(self, path: Optional[Path] = None):
        path = Path(path) if path else DATA_DIR / "orders.json"
        with open(path, encoding="utf-8") as f:
            self._orders = {o["order_id"]: o for o in json.load(f)["orders"]}
        self.fail_lookups = 0  # failure injection: next N lookups raise ServiceError

    def all_items(self) -> List[dict]:
        """Every item in the catalogue, used to tell when a named item isn't in the order."""
        return [copy.deepcopy(i) for o in self._orders.values() for i in o["items"]]

    def get_order(self, order_id: str) -> dict:
        if self.fail_lookups > 0:
            self.fail_lookups -= 1
            raise ServiceError("order service unavailable")
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFound(order_id)
        return copy.deepcopy(order)

    def mark_returned(self, order_id: str, sku: str) -> None:
        for item in self._orders[order_id]["items"]:
            if item["sku"] == sku:
                item["returned"] = True


class ReturnService:
    """Simulated write action. Records are kept in memory and optionally in a JSON file."""

    def __init__(self, orders: OrderService, today: Optional[date] = None,
                 store_path: Optional[Path] = None, pickup_days: int = 2):
        self._orders = orders
        self._today = today
        self._store_path = Path(store_path) if store_path else None
        self._pickup_days = pickup_days
        self._records: Dict[str, ReturnRecord] = {}
        self._counter = 0
        self.fail_writes = 0  # failure injection: next N writes raise ServiceError

    def _now(self) -> date:
        return self._today or date.today()

    def create_return(self, order_id: str, sku: str, reason: str,
                      resolution: str, refund_amount: float) -> ReturnRecord:
        if self.fail_writes > 0:
            self.fail_writes -= 1
            raise ServiceError("return service unavailable")
        order = self._orders.get_order(order_id)
        item = next((i for i in order["items"] if i["sku"] == sku), None)
        if item is None:
            raise OrderNotFound("%s/%s" % (order_id, sku))
        if item["returned"] or any(r.order_id == order_id and r.sku == sku
                                   for r in self._records.values()):
            raise DuplicateReturn(sku)

        self._counter += 1
        today = self._now()
        record = ReturnRecord(
            return_id="RET-%s-%04d" % (today.strftime("%Y%m%d"), self._counter),
            order_id=order_id,
            sku=sku,
            item_name=item["name"],
            reason=reason,
            resolution=resolution,
            refund_amount=refund_amount,
            created_on=today.isoformat(),
            pickup_date=(today + timedelta(days=self._pickup_days)).isoformat(),
        )
        self._records[record.return_id] = record
        self._orders.mark_returned(order_id, sku)
        self._persist()
        return record

    def get_return(self, return_id: str) -> Optional[ReturnRecord]:
        return self._records.get(return_id)

    def list_returns(self) -> List[ReturnRecord]:
        return list(self._records.values())

    def _persist(self) -> None:
        if self._store_path:
            self._store_path.write_text(
                json.dumps([r.to_dict() for r in self._records.values()], indent=2),
                encoding="utf-8")
