"""Make a follow-up question understandable without the conversation."""

import logging

from app.services.llm import ask_once

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Rewrite the user's new question so that it can be understood without the conversation. "
    "Replace words like it, that or the last one with what they refer to. If the new question "
    "already stands on its own or starts a new topic, repeat it unchanged. Do not answer it. "
    "Reply with the question only."
)
MAX_QUESTION_CHARS = 500
MAX_REWRITE_CHARS = 300
EARLIER_QUESTIONS_SENT = 2
TURNS_KEPT = 3


def recent_turns(history: list[dict[str, str]]) -> list[dict[str, str]]:
    """The messages from the third last question on, or all of them when there are fewer."""
    asked = [index for index, message in enumerate(history) if message.get("role") == "user"]
    start = asked[-TURNS_KEPT] if len(asked) >= TURNS_KEPT else 0
    return history[start:]


async def standalone_question(
    question: str,
    history: list[dict[str, str]],
    provider: str = "ollama",
    model: str | None = None,
) -> str:
    """The question rewritten by the model, or as typed when there is no usable rewrite."""
    new = _one_line(question)
    earlier = _earlier_questions(history)
    if not new or len(new) > MAX_QUESTION_CHARS or not earlier:
        return question
    lines = [f"Earlier question: {text}" for text in earlier]
    lines.append(f"New question: {new}")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]
    try:
        reply = await ask_once(messages, provider, model)
    except Exception as error:
        # Only the type: the message of the error can quote the conversation.
        logger.warning("Question rewrite failed: %s", type(error).__name__)
        return question
    return _usable_rewrite(reply) or question


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _earlier_questions(history: list[dict[str, str]]) -> list[str]:
    asked = [
        _one_line(message.get("content", ""))
        for message in history
        if message.get("role") == "user"
    ]
    return [text[:MAX_QUESTION_CHARS] for text in asked if text][-EARLIER_QUESTIONS_SENT:]


def _usable_rewrite(reply: str) -> str | None:
    text = reply.strip()
    if len(text) >= 2 and text.startswith('"') and text.endswith('"'):
        text = text[1:-1].strip()
    is_usable = len(text.splitlines()) == 1 and len(text) <= MAX_REWRITE_CHARS
    return text if is_usable else None
