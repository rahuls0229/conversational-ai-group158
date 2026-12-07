"""Command-line chat interface: python -m returns_assistant.cli"""
from __future__ import annotations

from . import build_assistant


def main() -> None:
    assistant = build_assistant()
    state = assistant.new_state()
    print("Assistant: " + assistant.greeting())
    print("(type 'quit' to exit)\n")
    while True:
        try:
            text = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text.strip().lower() in {"quit", "exit"}:
            break
        print("\nAssistant: " + assistant.respond(state, text) + "\n")


if __name__ == "__main__":
    main()
