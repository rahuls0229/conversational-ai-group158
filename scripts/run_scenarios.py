"""Run the five Phase I scenarios and print transcripts: python scripts/run_scenarios.py [--md]

Uses a pinned date (2026-11-30) and fresh services per scenario so output is reproducible.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from returns_assistant import ReturnsAssistant  # noqa: E402

TODAY = date(2026, 11, 30)

SCENARIOS = [
    ("S1 Happy path: defective item, refund",
     ["Hi, I want to return the wireless headphones from order ORD-1001, they stopped working",
      "refund", "yes"]),
    ("S2 Multi-turn: details arrive across turns",
     ["I need to return something", "ORD-1001", "the phone case", "it doesn't fit my phone", "exchange",
      "yes"]),
    ("S3 Correction: resolution, then item changed mid-conversation",
     ["I want to return the phone case from ORD-1001, it's too small", "refund",
      "actually I'd rather exchange it", "sorry, it's the headphones that are too small, not the case",
      "refund please", "yes"]),
    ("S4 Ineligible: outside the return window",
     ["Order ORD-1002 speaker is defective, I want a refund", "no thanks"]),
    ("S5 Not found / ambiguous reference",
     ["return order ORD-9999", "ORD-1001", "the headphones and the case", "the second one",
      "it arrived damaged", "refund", "yes"]),
]


def run(markdown: bool = False) -> str:
    out = []
    for title, turns in SCENARIOS:
        assistant = ReturnsAssistant(today=TODAY)
        state = assistant.new_state()
        out.append(("### " if markdown else "=== ") + title)
        for text in turns:
            out.append("**User:** " + text if markdown else "User: " + text)
            reply = assistant.respond(state, text)
            out.append(("**Assistant:** " if markdown else "Assistant: ") + reply)
            out.append("")
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    print(run("--md" in sys.argv))
