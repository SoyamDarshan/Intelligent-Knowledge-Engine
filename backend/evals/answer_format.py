"""The answer shape every model must reply in, and the quote check. No I/O, so it is unit tested."""

import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

# No two neighbouring parts can match the same characters, so a reply that never closes the fence
# is still rejected in linear time.
_FENCE = re.compile(r"\A```(?:json)?[^\S\n]*\n(.*)```\Z", re.DOTALL | re.IGNORECASE)
# Curly quotes, plus the two hyphens PDF text carries that are not "-": U+00AD and U+2010.
_PLAIN = str.maketrans("\u2018\u2019\u201c\u201d\u00ad\u2010", "''\"\"--")
_LINE_BREAK_HYPHEN = re.compile(r"-\s*\n\s*")
_HYPHEN_IN_WORD = re.compile(r"(?<=[^\W\d_])-(?=[^\W\d_])")
# A book's "[28]" or "[37, 38]", which a model leaves out. "a[0]" is not one: nothing precedes it.
_REFERENCE_MARK = re.compile(r"\s*(?<![\w\])])\[\d+(?:\s*[,\u2013-]\s*\d+)*\]")
# A line may end at a long dash, and the text then carries a space the printed page does not.
_LONG_DASH = re.compile(r"\s*([\u2013\u2014])\s*")


@dataclass(frozen=True)
class Claim:
    text: str
    source: int  # passage number, from 1
    quote: str


@dataclass(frozen=True)
class Answer:
    found: bool
    claims: tuple[Claim, ...]


def load_reply(raw: str) -> Any:
    """The JSON in a model's reply, fenced or bare, or None when it is not JSON."""
    text = raw.strip()
    fenced = _FENCE.match(text)
    try:
        return json.loads(fenced.group(1) if fenced else text)
    except (ValueError, RecursionError):
        return None


def parse_answer(raw: str) -> Answer | None:
    """The answer in a model's reply, or None when the reply is not in the agreed shape."""
    data = load_reply(raw)
    if not isinstance(data, dict) or not isinstance(data.get("found"), bool):
        return None
    items = data.get("claims", [])
    if not isinstance(items, list):
        return None
    if not data["found"]:
        return Answer(False, ())
    claims = tuple(claim for claim in map(_claim, items) if claim is not None)
    if len(claims) != len(items) or not claims:
        return None
    return Answer(True, claims)


def _claim(item: Any) -> Claim | None:
    if not isinstance(item, dict):
        return None
    text, source, quote = item.get("text"), item.get("source"), item.get("quote")
    # `type` rather than isinstance: JSON `true` is a bool, which counts as an int.
    if not isinstance(text, str) or type(source) is not int or not isinstance(quote, str):
        return None
    return Claim(text, source, quote)


def quote_found(claim: Claim, passages: Sequence[str]) -> bool:
    """Whether the quote is in the passage the claim cites, ignoring text extraction noise."""
    if not 1 <= claim.source <= len(passages):
        return False
    quote = _normalise(claim.quote)
    return bool(quote) and _holds(_normalise(passages[claim.source - 1]), quote)


def _holds(passage: str, quote: str) -> bool:
    """Whether the quote is in the passage without cutting a word or a number in two."""
    pattern = re.escape(quote)
    # Only an edge that is itself a word character can cut into one.
    if re.match(r"\w", quote[0]):
        pattern = r"(?<!\w)" + pattern
    if re.match(r"\w", quote[-1]):
        pattern += r"(?!\w)"
    # "." and "," between digits belong to the number.
    if quote[0].isdecimal():
        pattern = r"(?<!\d[.,])" + pattern
    if quote[-1].isdecimal():
        pattern += r"(?![.,]\d)"
    return re.search(pattern, passage) is not None


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_PLAIN)
    text = _LINE_BREAK_HYPHEN.sub("-", text)
    # A hyphen at a line end may split a word or belong to a compound, and the text alone
    # cannot tell which, so hyphens inside words are dropped on both sides.
    text = _HYPHEN_IN_WORD.sub("", text)
    text = _LONG_DASH.sub(r"\1", _REFERENCE_MARK.sub("", text))
    # A model writes 'these' for "these", to spare itself escaping them in JSON.
    text = text.replace('"', "'")
    return " ".join(text.split()).casefold()
