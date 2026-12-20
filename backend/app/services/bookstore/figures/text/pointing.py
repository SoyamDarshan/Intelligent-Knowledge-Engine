"""The book's own words about a figure page, kept exactly as printed, with where each came from.

No model is involved and nothing is rewritten or summarised: a piece is a run of the page's text
(white space made single), tagged with its PDF page and its kind:

* ``caption``: a sentence of this page that starts "Figure N" or "Fig. N".
* ``names-the-figure``: a sentence on this page or on the two pages either side that names one of
  this page's figure numbers, or points by phrase ("the drawing above", "the sketch on page N").
* ``nearby text``: this page's whole text, and the end of the page before and the start of the
  page after (a contiguous run each, cut at a word).

Flags say what could not be found: ``no_pointing_text`` (no caption and no sentence names the
figure, so only nearby text is left) and ``noisy_text`` (the text is mostly not words: a poor scan).
"""

import re
from dataclasses import dataclass

from app.services.bookstore.figures.text.context import (
    MIN_WORD_SHARE,
    MIN_WORDS,
    REACH,
    figure_numbers,
    names_figure,
    points_at,
    sentences,
    squash,
    usable_words,
)

CAPTION, NAMES, NEARBY = "caption", "names-the-figure", "nearby text"
NO_POINTING_TEXT, NOISY_TEXT = "no_pointing_text", "noisy_text"
EDGE_CHARS = 600  # taken from the page before and the page after
PAGE_CHARS = 6000  # a page's own text is kept whole up to this
_CAPTION_START = re.compile(r"^(?:Figures?|Figs?\.?)\s*\d", re.I)


@dataclass(frozen=True)
class Piece:
    page: int  # PDF page, counted from 1
    kind: str
    text: str


@dataclass(frozen=True)
class Pointing:
    pieces: tuple[Piece, ...]
    flags: tuple[str, ...]

    def of_kind(self, kind: str) -> list[Piece]:
        return [piece for piece in self.pieces if piece.kind == kind]


def _edge(text: str, tail: bool) -> str:
    """The last or first ``EDGE_CHARS`` of a page's text, without a word cut in half."""
    flat = squash(text)
    if len(flat) <= EDGE_CHARS:
        return flat
    cut = flat[-EDGE_CHARS:] if tail else flat[:EDGE_CHARS]
    return cut.split(" ", 1)[-1] if tail else cut.rsplit(" ", 1)[0]


def _names(sentence: str, numbers: set[str], close: bool, printed: str) -> bool:
    """Does the sentence name this page's figure? A neighbour's own caption does not."""
    if names_figure(sentence, numbers):
        return True
    return not _CAPTION_START.match(sentence) and points_at(sentence, close, printed)


def _named(pages: list[str], page: int, printed: str) -> list[Piece]:
    """Sentences, here and two pages either side, that name this page's figure."""
    own = squash(pages[page - 1])
    numbers = figure_numbers(own)
    found: list[Piece] = []
    for number in range(max(1, page - REACH), min(len(pages), page + REACH) + 1):
        for sentence in sentences(pages[number - 1]):
            if number == page and _CAPTION_START.match(sentence):
                continue  # a caption, kept as such
            if _names(sentence, numbers, abs(number - page) <= 1, printed):
                found.append(Piece(number, NAMES, sentence))
    return found


def _nearby(pages: list[str], page: int) -> list[Piece]:
    pieces = []
    if page > 1 and (before := _edge(pages[page - 2], tail=True)):
        pieces.append(Piece(page - 1, NEARBY, before))
    if own := squash(pages[page - 1])[:PAGE_CHARS]:
        pieces.append(Piece(page, NEARBY, own))
    if page < len(pages) and (after := _edge(pages[page], tail=False)):
        pieces.append(Piece(page + 1, NEARBY, after))
    return pieces


def _flags(pieces: list[Piece]) -> tuple[str, ...]:
    flags = []
    if not any(piece.kind in (CAPTION, NAMES) for piece in pieces):
        flags.append(NO_POINTING_TEXT)
    text = " ".join(piece.text for piece in pieces if piece.kind == NEARBY)
    words, share = usable_words(text)
    if text and (words < MIN_WORDS or share < MIN_WORD_SHARE):
        flags.append(NOISY_TEXT)
    return tuple(flags)


def collect_pointing(pages: list[str], labels: list[str], page: int) -> Pointing:
    """The pieces for ``page`` (1-based); ``labels`` are the books' printed page numbers."""
    printed = labels[page - 1] if page - 1 < len(labels) else ""
    captions = [
        Piece(page, CAPTION, sentence)
        for sentence in sentences(pages[page - 1])
        if _CAPTION_START.match(sentence)
    ]
    pieces = [*captions, *_named(pages, page, printed), *_nearby(pages, page)]
    return Pointing(tuple(pieces), _flags(pieces))
