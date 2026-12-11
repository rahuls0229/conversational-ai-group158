"""Dialogue manager: tracks state across turns, validates slots, applies corrections and acts."""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from . import nlg, nlu
from . import policy as P
from .services import (DuplicateReturn, OrderNotFound, OrderService, ReturnService,
                       ServiceError)
from .state import (AWAIT_CHANGE, AWAIT_CONFIRM, AWAIT_ITEM, AWAIT_NONE, AWAIT_ORDER,
                    AWAIT_REASON, AWAIT_RESOLUTION, DialogueState)


class ReturnsAssistant:
    """Stateless between users: callers keep one DialogueState per conversation."""

    def __init__(self, orders: Optional[OrderService] = None,
                 returns: Optional[ReturnService] = None,
                 policy: Optional[P.ReturnPolicy] = None,
                 today: Optional[date] = None):
        self.today = today or date.today()
        self.orders = orders or OrderService()
        self.policy = policy or P.ReturnPolicy()
        self.returns = returns or ReturnService(
            self.orders, today=self.today,
            pickup_days=self.policy.rules["pickup"]["days_after_request"])

    # ------------------------------------------------------------------ public
    def new_state(self) -> DialogueState:
        return DialogueState()

    def greeting(self) -> str:
        return nlg.intro()

    def respond(self, state: DialogueState, text: str) -> str:
        text = (text or "").strip()
        state.history.append({"role": "user", "text": text})
        reply = self._handle(state, text)
        state.history.append({"role": "assistant", "text": reply})
        return reply

    # ----------------------------------------------------------------- helpers
    def _reason_label(self, reason: str) -> str:
        return self.policy.reasons[reason]["label"]

    def _evaluate(self, state: DialogueState, reason: Optional[str] = None) -> P.Decision:
        return self.policy.evaluate(state.order, state.item, reason or state.reason or "other",
                                    self.today)

    def _labels(self, state: DialogueState) -> dict:
        item = state.item
        return {
            "order_id": state.order_id,
            "sku": item["name"] if item else None,
            "reason": self._reason_label(state.reason) if state.reason else None,
            "resolution": state.resolution,
        }

    def _with_reprompt(self, state: DialogueState, message: str) -> str:
        return message + "\n\n" + self._advance(state)

    # ---------------------------------------------------------------- main turn
    def _handle(self, state: DialogueState, text: str) -> str:
        if not text:
            return nlg.empty_input()
        if len(text) > nlg.MAX_INPUT_CHARS:
            return nlg.too_long()

        ex = nlu.parse(text, state.awaiting)

        if state.awaiting == AWAIT_NONE:
            return self._after_done(state, text, ex)
        if ex.cancel:
            state.reset_return()
            return nlg.cancelled()
        if ex.restart:
            state.reset_return()
            ex = nlu.parse(text, state.awaiting)
        if ex.out_of_scope:
            return self._with_reprompt(state, nlg.out_of_scope())
        no_slots = ex.order_id is None and ex.invalid_order_id is None and ex.reason is None
        if ex.policy_question and no_slots:
            return self._with_reprompt(
                state, nlg.policy_answer(self.policy, ex.refund_time_question))
        if (ex.greeting or ex.help) and no_slots and not ex.has_return_words and not state.order_id:
            return nlg.intro()

        was = state.awaiting
        before = state.slots()
        before_labels = self._labels(state)
        notes: List[str] = []

        error = self._apply_slots(state, ex, text, was, before, notes)
        if error:
            return error

        changed = state.slots() != before
        if was == AWAIT_CONFIRM and not changed and not notes:
            if ex.confirm:
                return self._execute(state)
            if ex.no and ex.resolution is None and ex.reason is None:
                state.awaiting = AWAIT_CHANGE
                return nlg.change_prompt(False)
        if was == AWAIT_CHANGE and not changed and not notes:
            return self._handle_change_turn(state, ex)

        prefix = self._change_summary(before, before_labels, state)
        parts = [p for p in (prefix, " ".join(notes)) if p]
        understood = changed or notes or (was == AWAIT_CONFIRM) or ex.has_return_words
        if not understood:
            parts.append(nlg.not_understood())
        reply = self._advance(state)
        return (" ".join(parts) + "\n\n" + reply) if parts else reply

    # ------------------------------------------------------------ slot filling
    def _apply_slots(self, state, ex, text, was, before, notes) -> Optional[str]:
        if ex.invalid_order_id:
            notes.append(nlg.invalid_order_id(ex.invalid_order_id))

        loaded = False
        if ex.order_id and ex.order_id != state.order_id:
            try:
                order = self.orders.get_order(ex.order_id)
            except OrderNotFound:
                notes.append(nlg.order_not_found(ex.order_id))
            except ServiceError:
                return nlg.service_error("look up your order")
            else:
                state.order_id, state.order = order["order_id"], order
                loaded = True
                state.sku = None
                state.resolution = None
                if len(order["items"]) == 1:
                    state.sku = order["items"][0]["sku"]

        matches = []
        if state.order:
            # once an item is chosen, only its main noun can switch it
            strict = state.sku is not None and not loaded
            matches = nlu.match_items(text, state.order["items"], awaiting_item=(was == AWAIT_ITEM),
                                      strict=strict)
            if not matches and self._names_other_item(text, state.order):
                notes.append(nlg.item_not_in_order(state.order["order_id"]))
                if loaded:
                    state.sku = None  # don't silently pick the only item in the order
            elif len(matches) == 1 and matches[0]["sku"] != state.sku:
                state.sku = matches[0]["sku"]
                state.resolution = None
            elif len(matches) > 1 and state.sku is None:
                notes.append(nlg.ambiguous_item(matches))

        reason = ex.reason
        if (reason is None and was == AWAIT_REASON and state.item and len(text) >= 4
                and ex.resolution is None and ex.order_id is None and not matches
                and not ex.yes and not ex.no and not ex.unclear):
            reason = "other"
        if reason:
            state.reason = reason

        if ex.resolution:
            state.resolution = ex.resolution

        if state.item and state.reason and state.resolution:
            decision = self._evaluate(state)
            if decision.eligible and decision.option(state.resolution) is None:
                why = decision.unavailable.get(state.resolution, "it doesn't apply to this return")
                notes.append("Sorry, a %s isn't available here: %s." % (state.resolution, why))
                prev = before["resolution"]
                state.resolution = prev if prev and decision.option(prev) else None
        return None

    def _names_other_item(self, text: str, order: dict) -> bool:
        """True if the user named a product that exists in the catalogue but not in this order."""
        skus = {i["sku"] for i in order["items"]}
        others = [i for i in self.orders.all_items() if i["sku"] not in skus]
        return bool(nlu.match_items(text, others, strict=True))

    def _change_summary(self, before: dict, before_labels: dict, state: DialogueState) -> str:
        after, after_labels = state.slots(), self._labels(state)
        names = {"order_id": "order", "sku": "item", "reason": "reason", "resolution": "resolution"}
        msgs = []
        for key, label in names.items():
            if before[key] is not None and after[key] is not None and before[key] != after[key]:
                msgs.append("%s changed from '%s' to '%s'"
                            % (label, before_labels[key], after_labels[key]))
        if not msgs:
            return ""
        return "Updated: " + "; ".join(msgs) + ". I've re-checked everything that depended on it."

    def _handle_change_turn(self, state: DialogueState, ex: nlu.Extraction) -> str:
        if ex.no or ex.bye or ex.thanks:
            state.reset_return()
            return "Alright, nothing was submitted. I'm here if you need anything else."
        if ex.yes:
            return "Great - tell me the order ID, item, reason, or whether you prefer a refund or exchange."
        ineligible = bool(state.item and not self._evaluate(state).eligible)
        return nlg.not_understood() + " " + nlg.change_prompt(ineligible)

    # -------------------------------------------------------- next question/act
    def _advance(self, state: DialogueState) -> str:
        if not state.order:
            state.awaiting = AWAIT_ORDER
            return nlg.ask_order()
        if not state.item:
            state.awaiting = AWAIT_ITEM
            return nlg.ask_item(state.order)

        decision = self._evaluate(state)
        if not decision.eligible:
            state.awaiting = AWAIT_CHANGE
            return (nlg.ineligible(decision, state.order, state.item, self.policy)
                    + "\n" + nlg.change_prompt(True))
        if not state.reason:
            state.awaiting = AWAIT_REASON
            return nlg.ask_reason(state.item)

        label = self._reason_label(state.reason)
        if not state.resolution or decision.option(state.resolution) is None:
            state.resolution = None
            state.awaiting = AWAIT_RESOLUTION
            return nlg.offer_options(decision, state.order, state.item, label)
        state.awaiting = AWAIT_CONFIRM
        return nlg.confirmation(decision, state.order, state.item, label, state.resolution)

    def _execute(self, state: DialogueState) -> str:
        decision = self._evaluate(state)
        option = decision.option(state.resolution)
        try:
            record = self.returns.create_return(state.order_id, state.sku, state.reason,
                                                state.resolution, option.amount)
        except ServiceError:
            return nlg.write_failed()
        except DuplicateReturn:
            state.awaiting = AWAIT_CHANGE
            return nlg.ineligible(P.Decision(P.ALREADY_RETURNED, False), state.order,
                                  state.item, self.policy)
        except OrderNotFound:
            state.awaiting = AWAIT_CHANGE
            return nlg.order_not_found(state.order_id)
        state.return_id = record.return_id
        state.awaiting = AWAIT_NONE
        return nlg.success(record, state.order, self._reason_label(state.reason))

    def _after_done(self, state: DialogueState, text: str, ex: nlu.Extraction) -> str:
        # The return already exists here, so never reply as if nothing was created.
        if "cancel" in text.lower() or (ex.cancel and ex.has_return_words):
            return nlg.cannot_cancel(state.return_id)
        if ex.cancel:
            return nlg.goodbye()
        if ex.restart or ex.order_id or (ex.has_return_words and not ex.thanks):
            state.reset_return()
            return self._handle(state, text)
        if ex.thanks or ex.bye or ex.no:
            return nlg.goodbye()
        if ex.policy_question:
            return nlg.policy_answer(self.policy, ex.refund_time_question)
        return nlg.after_done(state.return_id)
