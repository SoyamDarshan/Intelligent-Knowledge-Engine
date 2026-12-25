"""Tests for the rewrite of a follow-up question."""

import asyncio
import logging
from types import SimpleNamespace

import pytest

from app.core.settings import settings
from app.services.follow_up import recent_turns, standalone_question
from app.services.llm import ask_once

SYSTEM_TEXT = (
    "Rewrite the user's new question so that it can be understood without the conversation. "
    "Replace words like it, that or the last one with what they refer to. If the new question "
    "already stands on its own or starts a new topic, repeat it unchanged. Do not answer it. "
    "Reply with the question only."
)
NEW = "How is it different from that?"


def _user(content: str) -> dict[str, str]:
    return {"role": "user", "content": content}


def _assistant(content: str) -> dict[str, str]:
    return {"role": "assistant", "content": content}


def _turns(count: int) -> list[dict[str, str]]:
    return [
        message
        for number in range(1, count + 1)
        for message in (_user(f"Q{number}"), _assistant(f"A{number}"))
    ]


class FakeModel:
    """Stands in for `ask_once`: records its calls and replies or raises as told."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.reply = "A rewritten question?"
        self.error: BaseException | None = None

    async def __call__(self, messages, provider="ollama", model=None) -> str:
        self.calls.append((messages, provider, model))
        if self.error:
            raise self.error
        return self.reply

    @property
    def user_text(self) -> str:
        return self.calls[0][0][1]["content"]


@pytest.fixture
def fake_model(monkeypatch) -> FakeModel:
    fake = FakeModel()
    monkeypatch.setattr("app.services.follow_up.ask_once", fake)
    return fake


def _fake_acompletion(monkeypatch, content: str | None) -> dict:
    seen: dict = {}

    async def fake(**kwargs):
        seen.update(kwargs)
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    monkeypatch.setattr("app.services.llm.acompletion", fake)
    return seen


@pytest.mark.asyncio
async def test_r1_empty_history_keeps_the_question(fake_model):
    assert await standalone_question(NEW, []) == NEW
    assert fake_model.calls == []


@pytest.mark.asyncio
async def test_r2_history_of_only_an_answer_keeps_the_question(fake_model):
    assert await standalone_question(NEW, [_assistant("A1")]) == NEW
    assert fake_model.calls == []


@pytest.mark.asyncio
async def test_r3_sends_the_last_two_questions_and_no_answer(fake_model):
    await standalone_question("N", _turns(3))
    user_text = "Earlier question: Q2\nEarlier question: Q3\nNew question: N"
    messages = [{"role": "system", "content": SYSTEM_TEXT}, _user(user_text)]
    assert fake_model.calls == [(messages, "ollama", None)]


@pytest.mark.asyncio
async def test_r4_strips_spaces_and_quote_marks_from_the_reply(fake_model):
    fake_model.reply = ' "How is a linked list different from an array?" '
    result = await standalone_question(NEW, _turns(1))
    assert result == "How is a linked list different from an array?"


@pytest.mark.asyncio
@pytest.mark.parametrize("reply", ["", "   ", "One?\nTwo?", "x" * 301])
async def test_r5_unusable_reply_keeps_the_question(fake_model, reply):
    fake_model.reply = reply
    assert await standalone_question(NEW, _turns(1)) == NEW


@pytest.mark.asyncio
async def test_r6_failed_call_keeps_the_question_and_logs_the_type(fake_model, caplog):
    fake_model.error = RuntimeError("secret Q1")
    assert await standalone_question(NEW, _turns(1)) == NEW
    warnings = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "RuntimeError" in warnings[0].getMessage()
    assert warnings[0].exc_info is None
    for text in ("secret", "Q1", "A1", NEW):
        assert text not in warnings[0].getMessage()


@pytest.mark.asyncio
async def test_r7_too_long_question_is_not_rewritten(fake_model):
    question = "x" * 501
    assert await standalone_question(question, _turns(1)) == question
    assert fake_model.calls == []


@pytest.mark.asyncio
async def test_r8_cuts_an_earlier_question_to_500_characters(fake_model):
    await standalone_question("N", [_user("a" * 500 + "b" * 100)])
    assert fake_model.user_text == f"Earlier question: {'a' * 500}\nNew question: N"


@pytest.mark.asyncio
async def test_r9_asks_ollama_once_without_streaming(monkeypatch):
    seen = _fake_acompletion(monkeypatch, "reply")
    messages = [_user("hi")]
    assert await ask_once(messages) == "reply"
    assert seen == {
        "model": f"ollama/{settings.llm.default_model}",
        "messages": messages,
        "api_base": settings.llm.ollama_base_url,
        "think": False,
        "temperature": 0,
        "max_tokens": 100,
        "timeout": 60,
        "num_retries": 0,
    }


@pytest.mark.asyncio
async def test_r10_cloud_provider_gets_no_ollama_options(monkeypatch):
    seen = _fake_acompletion(monkeypatch, "reply")
    await ask_once([_user("hi")], "openai", "m")
    assert seen["model"] == "openai/m"
    assert "api_base" not in seen
    assert "think" not in seen


def test_r11_recent_turns_keeps_the_last_three_questions():
    history = _turns(4)
    assert recent_turns(history) == history[2:]
    assert history == _turns(4)


@pytest.mark.parametrize("history", [_turns(2), []])
def test_r12_recent_turns_keeps_a_short_history(history):
    assert recent_turns(history) == history


@pytest.mark.asyncio
async def test_blank_question_is_not_rewritten(fake_model):
    assert await standalone_question(" \n ", _turns(1)) == " \n "
    assert fake_model.calls == []


@pytest.mark.asyncio
async def test_white_space_becomes_one_space_in_what_is_sent(fake_model):
    history = [{"content": "no role"}, {"role": "user"}, _user("  a\n\n b  ")]
    await standalone_question(" c \t d ", history, "openai", "m")
    assert fake_model.user_text == "Earlier question: a b\nNew question: c d"
    assert fake_model.calls[0][1:] == ("openai", "m")


@pytest.mark.asyncio
async def test_a_single_quote_mark_is_kept(fake_model):
    fake_model.reply = '"'
    assert await standalone_question(NEW, _turns(1)) == '"'


@pytest.mark.asyncio
async def test_a_cancelled_request_is_not_caught(fake_model):
    fake_model.error = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        await standalone_question(NEW, _turns(1))


@pytest.mark.asyncio
async def test_a_reply_without_text_is_empty(monkeypatch):
    _fake_acompletion(monkeypatch, None)
    assert await ask_once([_user("hi")]) == ""


@pytest.mark.asyncio
async def test_ask_once_refuses_an_unknown_provider():
    with pytest.raises(ValueError, match="Unknown provider"):
        await ask_once([_user("hi")], "unknown")
