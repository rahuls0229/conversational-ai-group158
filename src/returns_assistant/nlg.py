"""Response generation. Every number and ID shown to the user comes from policy/service results."""
from __future__ import annotations

from typing import List

from . import policy as P
from .services import ReturnRecord

MAX_INPUT_CHARS = 1000

REASON_EXAMPLES = ("defective, damaged, wrong item received, not as described, "
                   "size/fit issue, or changed my mind")


def money(amount: float) -> str:
    return "Rs {:,.2f}".format(amount)


def intro() -> str:
    return ("Hi! I'm the Returns & Refund Assistant. I can check whether an item is eligible, "
            "explain your refund or exchange options, and start a return for you.\n"
            "To begin, please share your order ID (for example ORD-1001).")


def ask_order() -> str:
    return "Please share your order ID (format ORD-1234)."


def invalid_order_id(candidate: str) -> str:
    return ("'%s' doesn't look like a valid order ID. Order IDs look like ORD-1234 - "
            "could you check and send it again?" % candidate)


def order_not_found(order_id: str) -> str:
    return ("I couldn't find an order with ID %s. Please double-check the ID on your "
            "order confirmation and try again." % order_id)


def service_error(action: str) -> str:
    return ("Sorry, I couldn't %s because our order system is not responding right now. "
            "Nothing has been changed. Please try again in a moment." % action)


def write_failed() -> str:
    return ("Sorry, the return could not be created because the returns system is not "
            "responding. No return has been placed. Reply 'yes' to try again, or tell me "
            "what you'd like to change.")


def ask_item(order: dict) -> str:
    lines = ["Which item from order %s would you like to return?" % order["order_id"]]
    for i, item in enumerate(order["items"], 1):
        tag = " (already returned)" if item["returned"] else ""
        lines.append("  %d. %s - %s%s" % (i, item["name"], money(item["price"]), tag))
    lines.append("You can reply with the item name or its number. "
                 "I can process one item per return request.")
    return "\n".join(lines)


def item_not_in_order(order_id: str) -> str:
    return "That item isn't part of order %s." % order_id


def ambiguous_item(matches: List[dict]) -> str:
    names = " / ".join(m["name"] for m in matches)
    return ("That could refer to more than one item (%s). I can handle one item per return "
            "request - which one should we start with?" % names)


def ask_reason(item: dict) -> str:
    return ("What is the reason for returning the %s? For example: %s."
            % (item["name"], REASON_EXAMPLES))


def not_understood() -> str:
    return "Sorry, I didn't quite get that."


def empty_input() -> str:
    return "I didn't receive any message. Could you type your request again?"


def too_long() -> str:
    return "That message is too long for me to process. Please keep it under %d characters." % MAX_INPUT_CHARS


def out_of_scope() -> str:
    return ("I can only help with returns, refunds and exchanges. For things like order tracking, "
            "address changes or speaking to a person, please contact customer support.")


def cancelled() -> str:
    return "Okay, I've stopped here. No return has been created. Say 'new return' whenever you're ready."


def goodbye() -> str:
    return "Thanks for contacting us. Have a great day!"


def change_prompt(ineligible: bool) -> str:
    if ineligible:
        return "Would you like me to check a different item or order? Just share the order ID or item."
    return ("No problem - nothing has been submitted. What would you like to change: "
            "the item, the reason, or refund vs exchange?")


def policy_answer(policy: P.ReturnPolicy, refund_time_only: bool) -> str:
    if refund_time_only:
        r = policy.rules["refund"]
        return "Refunds go to your %s within %s." % (r["method"], r["business_days"])
    return "Here is our returns policy:\n" + "\n".join("  - " + s for s in policy.summary())


def cannot_cancel(return_id: str) -> str:
    return ("Your return %s has already been created, and I can't cancel it from this chat. "
            "Please contact customer support if you need it cancelled." % return_id)


def after_done(return_id: str) -> str:
    return ("Your return %s has already been created. Say 'new return' if you'd like to "
            "return another item." % return_id)


def ineligible(decision: P.Decision, order: dict, item: dict, policy: P.ReturnPolicy) -> str:
    name, oid = item["name"], order["order_id"]
    code = decision.code
    if code == P.NOT_DELIVERED:
        return ("Order %s hasn't been delivered yet (status: %s), so the %s can't be returned "
                "yet. You can start a return once it is delivered." % (oid, order["status"], name))
    if code == P.ALREADY_RETURNED:
        return "The %s from order %s already has a return on record, so I can't create another." % (name, oid)
    if code == P.FINAL_SALE:
        return "Sorry, the %s was a final-sale item, and final-sale items can't be returned." % name
    if code == P.NON_RETURNABLE_CATEGORY:
        return "Sorry, %s items can't be returned under our policy." % item["category"]
    msg = ("Sorry, the %s is outside the %d-day return window for %s - it was delivered %d days ago."
           % (name, decision.window_days, item["category"], decision.days_since_delivery))
    return msg + (" " + decision.hint if decision.hint else "")


def _option_line(opt: P.ResolutionOption, payment_method: str) -> str:
    if opt.kind == P.REFUND:
        line = "Refund of %s to your original payment method (%s)" % (money(opt.amount), payment_method)
        if opt.deductions:
            line += ", after %s in return fees" % money(opt.deductions)
        return line
    return "Exchange for the same item at no cost"


def offer_options(decision: P.Decision, order: dict, item: dict, reason_label: str) -> str:
    lines = ["The %s is eligible for return (delivered %d days ago, within the %d-day window; "
             "reason: %s). Your options:"
             % (item["name"], decision.days_since_delivery, decision.window_days, reason_label)]
    for opt in decision.options:
        lines.append("  - %s" % _option_line(opt, order["payment_method"]))
    for kind, why in decision.unavailable.items():
        lines.append("  - %s is not available: %s" % (kind.capitalize(), why))
    choices = " or ".join(o.kind for o in decision.options)
    lines.append("Would you like a %s?" % choices)
    return "\n".join(lines)


def confirmation(decision: P.Decision, order: dict, item: dict, reason_label: str, resolution: str) -> str:
    opt = decision.option(resolution)
    lines = ["Please review your return request:",
             "  Order:      %s" % order["order_id"],
             "  Item:       %s (%s)" % (item["name"], money(item["price"])),
             "  Reason:     %s" % reason_label,
             "  Resolution: %s" % _option_line(opt, order["payment_method"]),
             "Shall I submit this return? (yes / no)"]
    return "\n".join(lines)


def success(record: ReturnRecord, order: dict, reason_label: str) -> str:
    if record.resolution == P.REFUND:
        outcome = "Refund of %s to %s" % (money(record.refund_amount), order["payment_method"])
    else:
        outcome = "Free exchange"
    return "\n".join([
        "Your return has been created.",
        "  Return ID:   %s" % record.return_id,
        "  Order/Item:  %s / %s" % (record.order_id, record.item_name),
        "  Reason:      %s" % reason_label,
        "  Resolution:  %s" % outcome,
        "  Pickup date: %s (status: %s)" % (record.pickup_date, record.status),
        "Please keep the item packed and ready for pickup. Is there anything else I can help with?",
    ])
