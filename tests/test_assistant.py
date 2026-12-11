"""Scenario, negative/edge and unit tests. Expected values come from data/*.json and the pinned date 2026-11-30."""
from datetime import date

from returns_assistant import ReturnsAssistant, nlu
from returns_assistant import policy as P
from returns_assistant.services import OrderService, ServiceError

TODAY = date(2026, 11, 30)


# ---------------------------------------------------------------- scenario tests
def test_t1_happy_path_defective_refund_creates_return(chat):
    reply = chat("I want to return the wireless headphones from ORD-1001, they stopped working")
    assert "Refund of Rs 2,999.00" in reply and "Exchange" in reply
    assert "Shall I submit" in chat("refund")
    reply = chat("yes")
    assert "RET-20261130-0001" in reply
    record = chat.bot.returns.get_return("RET-20261130-0001")
    assert (record.order_id, record.sku, record.resolution, record.refund_amount) == (
        "ORD-1001", "SKU-H100", "refund", 2999.0)


def test_t2_multi_turn_slot_filling_asks_for_missing_details(chat):
    assert "order ID" in chat("I need to return something")
    assert "Which item" in chat("ORD-1001")
    assert "reason" in chat("the phone case").lower()
    assert "eligible" in chat("it doesn't fit my phone")
    assert "Shall I submit" in chat("exchange")
    assert "RET-" in chat("yes")
    assert chat.bot.returns.list_returns()[0].resolution == "exchange"


def test_t3_correction_of_item_recomputes_fees(chat):
    chat("return the phone case from ORD-1001, it's too small")
    chat("refund")
    reply = chat("sorry, it's the headphones that are too small, not the case")
    assert "item changed from 'Phone Case' to 'Wireless Headphones'" in reply
    reply = chat("refund please")
    # 2999 - 15% restocking (449.85) - 50 shipping
    assert "Rs 2,499.15" in reply
    assert chat.state.sku == "SKU-H100"


def test_t4_correction_of_resolution_after_summary(chat):
    chat("ORD-1001 phone case is damaged")
    assert "Shall I submit" in chat("refund")
    reply = chat("actually I'd rather exchange it")
    assert "resolution changed from 'refund' to 'exchange'" in reply
    assert "Exchange for the same item" in reply
    assert chat.bot.returns.list_returns() == []  # nothing written before confirmation


def test_t5_outside_return_window_is_rejected_with_warranty_hint(chat):
    reply = chat("Order ORD-1002 speaker is defective, I want a refund")
    assert "outside the 15-day return window" in reply and "warranty" in reply
    assert chat.bot.returns.list_returns() == []


def test_t6_unknown_order_then_ambiguous_item(chat):
    assert "couldn't find an order with ID ORD-9999" in chat("return order ORD-9999")
    chat("ORD-1001")
    assert "more than one item" in chat("the headphones and the case")
    assert "Phone Case" in chat("the second one")
    assert chat.state.sku == "SKU-C200"


def test_t7_order_change_keeps_reason_and_rechecks_eligibility(chat):
    chat("ORD-1001 headphones are damaged")
    reply = chat("sorry, wrong order, it's ORD-1002")
    assert "order changed from 'ORD-1001' to 'ORD-1002'" in reply
    assert "outside the 15-day return window" in reply


def test_t8_exchange_unavailable_when_out_of_stock(chat):
    reply = chat("ORD-1006 t-shirt is too small")
    assert "Exchange is not available" in reply
    reply = chat("exchange please")
    assert "isn't available" in reply and "Would you like a refund?" in reply


def test_t9_policy_question_answered_without_losing_progress(chat):
    chat("ORD-1001 headphones defective")
    reply = chat("how long will the refund take?")
    assert "5-7 business days" in reply and "refund or exchange" in reply
    assert chat.state.sku == "SKU-H100"


# ------------------------------------------------------- negative and edge tests
def test_n1_service_error_on_write_is_reported_and_retry_works(chat):
    chat("ORD-1001 headphones defective")
    chat("refund")
    chat.bot.returns.fail_writes = 1
    reply = chat("yes")
    assert "could not be created" in reply and "RET-" not in reply
    assert chat.bot.returns.list_returns() == []
    assert "RET-20261130-0001" in chat("yes")


def test_n2_service_error_on_lookup_changes_nothing(chat):
    chat.bot.orders.fail_lookups = 1
    assert "not responding" in chat("return ORD-1001")
    assert chat.state.order_id is None


def test_n3_empty_and_gibberish_input(chat):
    assert "didn't receive" in chat("   ")
    assert "didn't quite get that" in chat("asdf qwerty zzz")
    assert chat.state.awaiting == "order"


def test_n4_malformed_order_id_asks_again(chat):
    assert "doesn't look like a valid order ID" in chat("my order id is ABC12")
    assert chat.state.order_id is None


def test_n5_out_of_scope_request_declined(chat):
    reply = chat("where is my package?")
    assert "only help with returns" in reply and "order ID" in reply


def test_n6_final_sale_not_delivered_and_non_returnable(chat):
    assert "final-sale" in chat("return ORD-1004, it's damaged")
    chat("start over")
    assert "hasn't been delivered" in chat("return ORD-1005, it's defective")
    chat("start over")
    assert "perishables items can't be returned" in chat("return ORD-1007, I changed my mind")


def test_n7_already_returned_item_cannot_be_returned_again(chat):
    chat("ORD-1006")
    assert "already has a return" in chat("the water bottle, it's broken")


def test_n8_declining_confirmation_creates_nothing(chat):
    chat("ORD-1001 headphones defective")
    chat("refund")
    assert "nothing has been submitted" in chat("no")
    assert chat.bot.returns.list_returns() == []


def test_n9_overlong_input_rejected(chat):
    assert "too long" in chat("a" * 2000)


def test_n10_double_return_blocked_after_success(chat):
    chat("ORD-1001 headphones defective")
    chat("refund")
    chat("yes")
    reply = chat("return ORD-1001 headphones again, defective")
    assert "already has a return" in reply
    assert len(chat.bot.returns.list_returns()) == 1


def test_n11_only_a_clear_yes_submits():
    for text, submitted in [("ok wait, don't submit yet", False), ("sure, but not now", False),
                            ("correct the reason please", False), ("please", False),
                            ("yes please", True), ("ok go ahead", True)]:
        b = ReturnsAssistant(today=TODAY)
        state = b.new_state()
        b.respond(state, "ORD-1001 headphones defective")
        b.respond(state, "refund")
        b.respond(state, text)
        assert bool(b.returns.list_returns()) == submitted, text


def test_n12_cancel_after_submission_does_not_deny_the_return(chat):
    chat("ORD-1001 headphones defective")
    chat("refund")
    chat("yes")
    reply = chat("cancel the return")
    assert "RET-20261130-0001" in reply and "can't cancel" in reply
    assert "No return has been created" not in reply
    assert len(chat.bot.returns.list_returns()) == 1


def test_n13_mentioning_my_phone_keeps_the_chosen_item(chat):
    chat("return the headphones from ORD-1001")
    reply = chat("they don't connect to my phone")
    assert chat.state.sku == "SKU-H100" and "item changed" not in reply


def test_n14_negated_reason_and_refund(chat):
    chat("ORD-1001 headphones are not damaged, I just changed my mind")
    assert chat.state.reason == "changed_mind"
    chat("start over")
    chat("ORD-1001 phone case is damaged")
    chat("I don't want a refund")
    assert chat.state.reason == "damaged"


def test_n15_corrected_order_id_in_one_message(chat):
    chat("ORD-1002 no wait ORD-1001 headphones defective")
    assert chat.state.order_id == "ORD-1001"


def test_n16_unsure_or_question_is_not_taken_as_reason(chat):
    chat("ORD-1001 phone case")
    for text in ["i don't know", "hmm let me think", "what colours do you have"]:
        reply = chat(text)
        assert chat.state.reason is None and "reason" in reply, text


def test_n17_item_not_in_order_is_not_silently_replaced(chat):
    reply = chat("return the headphones from ORD-1002, defective")
    assert "isn't part of order ORD-1002" in reply
    assert chat.state.sku is None and "Which item" in reply
    chat("the speaker")
    assert chat.state.sku == "SKU-S300"


# ------------------------------------------------------------------- unit tests
def test_nlu_order_id_extraction():
    assert nlu.extract_order_id("my order is ord 1001 please") == ("ORD-1001", None)
    assert nlu.extract_order_id("order #1003") == ("ORD-1003", None)
    assert nlu.extract_order_id("ORD-12") == (None, "12")
    assert nlu.extract_order_id("hello") == (None, None)


def test_nlu_multiple_details_in_one_message():
    ex = nlu.parse("Refund for ORD-1001 please, the headphones arrived broken")
    assert (ex.order_id, ex.reason, ex.resolution) == ("ORD-1001", "damaged", "refund")


def test_nlu_negated_resolution():
    assert nlu.extract_resolution("exchange it instead of a refund") == "exchange"


def test_policy_fees_and_window_boundary():
    policy = P.ReturnPolicy()
    order = OrderService().get_order("ORD-1002")  # electronics delivered 2026-11-10
    item = order["items"][0]
    assert policy.evaluate(order, item, "defective", date(2026, 11, 25)).eligible  # day 15
    assert policy.evaluate(order, item, "defective", date(2026, 11, 26)).code == P.WINDOW_EXPIRED
    d = policy.evaluate(order, item, "changed_mind", date(2026, 11, 20))
    assert d.option(P.REFUND).amount == round(3499 - 3499 * 0.15 - 50, 2)


def test_order_service_raises_on_injected_failure():
    svc = OrderService()
    svc.fail_lookups = 1
    try:
        svc.get_order("ORD-1001")
        assert False, "expected ServiceError"
    except ServiceError:
        pass
    assert svc.get_order("ORD-1001")["order_id"] == "ORD-1001"


def test_nlu_negations_and_last_order_id():
    assert nlu.extract_reason("they are not damaged, I just changed my mind") == "changed_mind"
    assert nlu.extract_reason("the headphones isn't working") == "defective"
    assert nlu.extract_reason("I don't want a refund") is None
    assert nlu.parse("I do not want to return it anymore").cancel
    assert nlu.extract_order_id("ORD-1002 no wait ORD-1001") == ("ORD-1001", None)


def test_nlu_item_match_uses_main_noun():
    items = OrderService().get_order("ORD-1001")["items"]
    names = lambda text, **kw: [i["name"] for i in nlu.match_items(text, items, **kw)]
    assert names("they don't connect to my phone", strict=True) == []
    assert names("headphones won't pair with my phone") == ["Wireless Headphones"]
    assert names("the phone case") == ["Phone Case"]

