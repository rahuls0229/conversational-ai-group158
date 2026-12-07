import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from returns_assistant import ReturnsAssistant  # noqa: E402

TODAY = date(2026, 11, 30)


@pytest.fixture
def bot():
    return ReturnsAssistant(today=TODAY)


@pytest.fixture
def chat(bot):
    state = bot.new_state()

    def say(text):
        return bot.respond(state, text)

    say.state = state
    say.bot = bot
    return say
