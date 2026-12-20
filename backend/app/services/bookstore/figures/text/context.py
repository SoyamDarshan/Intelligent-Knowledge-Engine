"""Pick what the book's own text says about a figure page, to hand to the vision model.

Three cases, tried in this order, and the record says which one applied and which PDF pages the
text came from:

* ``figure-numbers``: the page itself names a figure ("Fig. 6.10", "Figure 67"). Sentences on
  this page and on the two pages before and after that name the same number are added.
* ``pointer-phrases``: no figure number, but a sentence says "the drawing above", "the chart
  opposite" or "the sketch on page 41" (this page's printed number). Those sentences are added.
* ``nearby-text``: hand-lettered or sketchbook pages with neither. The page's own text, and the
  last and first words of the pages around it, are the nearest body text.

The book text is capped at ``MAX_CHARS`` characters (about 800 tokens, headings extra), so the page image, the question and a
600-token answer fit in the 8192-token window the describer asks for. A page whose text has fewer
than ``MIN_WORDS`` usable words, or where most tokens are not words (a noisy scan), is case
``none``: the describer then falls back to the version 2 question and the record says so.
"""

import json
import re
from dataclasses import dataclass

OWN_CAP = 1400  # characters of the page's own text
POINTING_CAP = 1200  # characters of sentences from the other pages
NEIGHBOUR_CAP = 300  # characters taken from each page next door in the nearby-text case
MAX_CHARS = OWN_CAP + POINTING_CAP + 2 * NEIGHBOUR_CAP
REACH = 2  # pages before and after to look through
MIN_WORDS = 15
MIN_WORD_SHARE = 0.5
NONE = "none"

FIGURE = re.compile(r"\b(?:Figures?|Figs?\.?)\s*(\d[\w]*(?:[.\-–]\d+)*)", re.I)
_PICTURE = r"(?:drawing|picture|illustration|diagram|photo(?:graph)?|chart|sketch|image|painting)"
_DIRECTION = re.compile(
    rf"\b(?:the|this|these)\s+(?:\w+\s+){{0,2}}?{_PICTURE}s?\s+"
    r"(?:above|below|opposite|overleaf|at (?:the )?(?:left|right|top|bottom)|"
    r"on the (?:left|right|facing page|next page|previous page|opposite page))\b",
    re.I,
)
_ON_PAGE = re.compile(rf"\b{_PICTURE}s?\s+on\s+page\s+(\w+)", re.I)
_ABBREVIATION = re.compile(r"\b(Figs?|Nos?)\.", re.I)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])")
_WORD = re.compile(r"[A-Za-z][A-Za-z'’\-]{2,}[.,;:!?)\"”]*")


@dataclass(frozen=True)
class PageText:
    case: str
    pages: tuple[int, ...]  # PDF pages the text came from, in order
    text: str  # exactly what the model is told, headings included ("" for case none)
    usable_words: int
    capped: bool  # some text was left out to stay within MAX_CHARS

    @property
    def usable(self) -> bool:
        return self.case != NONE

    def source(self) -> str:
        """The record of where the text came from, as a JSON object."""
        return json.dumps(
            {
                "case": self.case,
                "pages": list(self.pages),
                "usable_words": self.usable_words,
                "capped": self.capped,
                "chars": len(self.text),
                "max_chars": MAX_CHARS,
            }
        )


def squash(text: str) -> str:
    """Whitespace to single spaces; nothing else is changed."""
    return " ".join(text.split())


def _flat(text: str) -> str:
    """One line; a lost character between letters was an apostrophe, any other is dropped."""
    return " ".join(re.sub(r"(?<=\w)\ufffd(?=\w)", "'", text).replace("\ufffd", "").split())


def sentences(text: str) -> list[str]:
    """Split at sentence ends; the full stop of "Fig." is not one. The words are not changed."""
    guarded = _ABBREVIATION.sub(lambda m: m.group(1) + "\u2024", squash(text))
    return [part.replace("\u2024", ".") for part in _SENTENCE.split(guarded) if part]


def usable_words(text: str) -> tuple[int, float]:
    """How many tokens read as words, and what share of all tokens they are."""
    tokens = text.split()
    words = sum(1 for token in tokens if _WORD.fullmatch(token))
    return words, (words / len(tokens) if tokens else 0.0)


def _fit(text: str, cap: int) -> tuple[str, bool]:
    """Cut at the last sentence end within ``cap``; a text with none is cut at a word."""
    if len(text) <= cap:
        return text, False
    cut = text[:cap]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return (cut[: end + 1] if end > cap // 2 else cut.rsplit(" ", 1)[0]), True


def figure_numbers(own: str) -> set[str]:
    return {match.group(1).rstrip(".-–") for match in FIGURE.finditer(own)}


def names_figure(sentence: str, numbers: set[str]) -> bool:
    return any(m.group(1).rstrip(".-–") in numbers for m in FIGURE.finditer(sentence))


def points_at(sentence: str, here: bool, printed: str) -> bool:
    """A sentence that points at a picture by phrase; direction words only count next door."""
    match = _ON_PAGE.search(sentence)
    return bool(printed and match and match.group(1) == printed) or (
        here and bool(_DIRECTION.search(sentence))
    )


def _pointing(
    pages: list[str], page: int, numbers: set[str], printed: str
) -> tuple[list[tuple[int, str]], bool]:
    """Sentences on the pages around ``page`` that name the figure, and whether any did by phrase."""
    found: list[tuple[int, str]] = []
    by_phrase = False
    for number in range(max(1, page - REACH), min(len(pages), page + REACH) + 1):
        for sentence in sentences(pages[number - 1]):
            named = names_figure(sentence, numbers)
            phrase = not named and points_at(sentence, abs(number - page) <= 1, printed)
            if (named or phrase) and (number, sentence) not in found:
                found.append((number, sentence))
                by_phrase = by_phrase or phrase
    return found, by_phrase


def _sections(
    pages: list[str], page: int, case: str, extra: list[tuple[int, str]]
) -> list[tuple[str, list[int], str, int]]:
    """(heading, pages, text, cap) for each part handed over."""
    parts = [("Text on this page", [page], _flat(pages[page - 1]), OWN_CAP)]
    if case == "nearby-text":
        before = _flat(pages[page - 2])[-NEIGHBOUR_CAP:] if page > 1 else ""
        after = _flat(pages[page])[:NEIGHBOUR_CAP] if page < len(pages) else ""
        parts += [
            ("Text just before this page", [page - 1], before, NEIGHBOUR_CAP),
            ("Text just after this page", [page + 1], after, NEIGHBOUR_CAP),
        ]
    elif extra:
        label = "naming the same figure" if case == "figure-numbers" else "pointing at the picture"
        where = sorted({number for number, _ in extra})
        parts.append((f"Sentences {label}", where, " ".join(s for _, s in extra), POINTING_CAP))
    return parts


def _render(parts: list[tuple[str, list[int], str, int]]) -> tuple[str, str, tuple[int, ...], bool]:
    """The text as handed over, the same text without headings, the pages used, and if cut."""
    capped = False
    blocks: list[str] = []
    bare: list[str] = []
    used: set[int] = set()
    for heading, where, text, cap in parts:
        text, cut = _fit(text, cap)
        capped = capped or cut
        if text:
            blocks.append(f"[{heading}, page {', '.join(map(str, where))}]\n{text}")
            bare.append(text)
            used.update(where)
    return "\n\n".join(blocks), " ".join(bare), tuple(sorted(used)), capped


def collect(pages: list[str], labels: list[str], page: int) -> PageText:
    """The text to give the model with ``page`` (1-based); ``labels`` are the printed numbers."""
    own = _flat(pages[page - 1])
    numbers = figure_numbers(own)
    printed = labels[page - 1] if page - 1 < len(labels) else ""
    extra, by_phrase = _pointing(pages, page, numbers, printed)
    own_fitted, _ = _fit(own, OWN_CAP)
    extra = [(n, s) for n, s in extra if not (n == page and s in own_fitted)]
    case = "figure-numbers" if numbers else "pointer-phrases" if by_phrase else "nearby-text"
    text, bare, used, capped = _render(_sections(pages, page, case, extra))
    words, share = usable_words(bare)
    if words < MIN_WORDS or share < MIN_WORD_SHARE:
        return PageText(NONE, (), "", words, capped)
    return PageText(case, used, text, words, capped)
