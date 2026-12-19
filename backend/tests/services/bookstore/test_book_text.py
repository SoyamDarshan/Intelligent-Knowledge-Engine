from app.services.bookstore.clean import is_listing_page, strip_running_lines
from app.services.bookstore.extract import heading_paths, publication_year
from app.services.bookstore.pieces import WINDOW, make_pieces


def test_running_headers_and_page_numbers_are_removed():
    pages = [f"Chapter 1 Caching\nbody text number {chr(97 + i)}\n{i}" for i in range(8)]

    cleaned = strip_running_lines(pages)

    assert cleaned[3] == "body text number d"


def test_contents_and_index_pages_are_skipped():
    contents = "\n".join(f"Topic {i} ........ {i}" for i in range(10))
    index = "\n".join(f"term{i}, 12, 40-41" for i in range(10))
    prose = "\n".join("A sentence about queues and their consumers." for _ in range(10))

    assert is_listing_page(contents, 0.02)
    assert is_listing_page(index, 0.98)
    assert not is_listing_page(prose, 0.5)


def test_pieces_keep_page_and_bookmark_section():
    pieces = make_pieces(["First page. " * 20, "Second page. " * 20], [1, 2], 100)

    assert {(p.page, p.section) for p in pieces} == {(1, 1), (2, 2)}
    assert [p.position for p in pieces] == list(range(len(pieces)))
    assert all(len(p.text) <= 100 and p.text.endswith(".") for p in pieces)


def test_without_bookmarks_sections_are_windows_of_pieces():
    pieces = make_pieces(["word " * 400], [], 100)

    assert [p.section for p in pieces[: WINDOW + 1]] == [0] * WINDOW + [1]


def test_unreadable_font_output_is_not_stored():
    garbage = "\x03\x02\x08 " * 30

    assert make_pieces([garbage, garbage, "A readable line."], [], 100) == []
    assert [p.text for p in make_pieces(["Fine text. " * 3, "Also fine.", garbage], [], 100)]


def test_publication_year_prefers_copyright_then_file_name():
    assert publication_year("x (2001)", ["Copyright © 2017 Someone"]) == 2017
    assert publication_year("Web scalability (2015)", ["nothing"]) == 2015
    assert publication_year("plain", ["nothing"]) is None


def test_heading_path_follows_the_bookmark_levels():
    outline = [(1, "One", 1), (2, "A", 2), (1, "Two", 3)]

    assert heading_paths(outline, 3) == ["One", "One > A", "Two"]


def test_pieces_carry_heading_and_printed_page_label():
    [piece] = make_pieces(["Short page."], [1], 100, ["Intro"], ["ix"])

    assert (piece.heading, piece.label) == ("Intro", "ix")
