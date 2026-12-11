"""Streamlit chat page for the Returns and Refund Assistant: streamlit run app.py"""
import os
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
# The sample orders are built around this date, so pin it unless the caller overrides it.
os.environ.setdefault("ASSISTANT_TODAY", "2026-11-30")

from returns_assistant import build_assistant  # noqa: E402

st.set_page_config(page_title="Returns and refund assistant", page_icon=":material/assignment_return:")


def start_conversation() -> None:
    assistant = build_assistant()
    st.session_state.assistant = assistant
    st.session_state.dialogue = assistant.new_state()
    st.session_state.messages = [{"role": "assistant", "content": assistant.greeting()}]


if "assistant" not in st.session_state:
    start_conversation()

assistant = st.session_state.assistant
dialogue = st.session_state.dialogue

st.title("Returns and refund assistant")
st.caption("Conversational AI Assignment 1, Group 158. All orders and returns are synthetic.")

with st.sidebar:
    st.button("New conversation", icon=":material/restart_alt:", on_click=start_conversation, width="stretch")
    st.caption("Policy date: %s" % assistant.today.isoformat())
    st.subheader("Sample orders")
    st.markdown(
        "- ORD-1001: headphones and phone case\n"
        "- ORD-1002: speaker, outside window\n"
        "- ORD-1003: apparel, outside window\n"
        "- ORD-1004: final-sale item\n"
        "- ORD-1005: not yet delivered\n"
        "- ORD-1006: t-shirt and returned item\n"
        "- ORD-1007: perishable item"
    )
    with st.expander("Conversation state"):
        st.json(dialogue.to_dict())

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.text(message["content"])

if prompt := st.chat_input("Type your message, for example: return ORD-1001 headphones, defective"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.session_state.messages.append({"role": "assistant", "content": assistant.respond(dialogue, prompt)})
    st.rerun()
