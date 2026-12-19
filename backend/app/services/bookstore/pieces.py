"""Cut a book into small pieces, each belonging to a section."""

from bisect import bisect_right  # noqa: I001 baseline
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.services.bookstore.clean import is_garbled, is_listing_page, strip_running_lines

WINDOW = 4  # pieces per section when a book has no bookmarks

# Paragraph, line, sentence end, word.
_SEPARATORS = [r"\n\n", r"\n", r"(?<=[.!?]) ", " ", ""]


@dataclass(frozen=True)
class Piece:
    position: int  # order in the book, from 0
    page: int  # counted from 1
    section: int
    text: str
    heading: str = ""
    label: str = ""  # the page number printed in the book


def make_pieces(
    pages: list[str],
    section_starts: list[int],
    piece_chars: int,
    headings: list[str] | None = None,
    labels: list[str] | None = None,
) -> list[Piece]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=piece_chars,
        chunk_overlap=0,  # neighbours are joined at search time, so overlap would repeat text
        separators=_SEPARATORS,
        is_separator_regex=True,
    )
    cleaned = strip_running_lines(pages) if len(pages) > 1 else pages
    pieces: list[Piece] = []
    garbled = 0
    for number, text in enumerate(cleaned, start=1):
        if is_listing_page(text, number / len(cleaned)):
            continue
        for part in splitter.split_text(text):
            if not part.strip():
                continue
            if is_garbled(part):
                garbled += 1
                continue
            position = len(pieces)
            section = bisect_right(section_starts, number) if section_starts else position // WINDOW
            heading = headings[number - 1] if headings else ""
            label = labels[number - 1] if labels else ""
            pieces.append(Piece(position, number, section, part.strip(), heading, label))
    # A mostly unreadable book has no usable text; its few legible scraps would mislead.
    return [] if garbled > len(pieces) else pieces
