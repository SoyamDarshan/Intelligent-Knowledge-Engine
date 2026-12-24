"""The quotes in an explanation's footnotes, checked against a small made-up store."""

import pytest

from app.services.bookstore.catalog import Catalog
from app.services.bookstore.pieces import Piece
from app.services.explanations.quotes import Problem, Report, check_quotes

NOT_FOUND = "quote not found on the cited pages"

PAGES = {
    1: "A lease is a lock with a timeout.\nThe holder must renew it.",
    2: 'Clocks drift. We call this "clock skew" in practice.',
    4: "Fencing tokens protect the storage from a client",
    5: "whose lease has expired. Exam-\nple: the ﬁle server's “epoch” number.",
}


@pytest.fixture
def make_catalog(tmp_path):
    made = []

    def make(*names, pages=299):
        catalog = Catalog(tmp_path / f"{len(made)}" / "books.db")
        made.append(catalog)
        for number, name in enumerate(names):
            pieces = [Piece(i, page, 0, text) for i, (page, text) in enumerate(PAGES.items())]
            catalog.add(f"{number}.pdf", name, f"hash{number}", None, pages, pieces)
        return catalog

    yield make
    for catalog in made:
        catalog.close()


@pytest.fixture
def catalog(make_catalog):
    return make_catalog("SystemDesignInterview")


def note(quote, pages="page 1", book="SystemDesignInterview", label="1"):
    return f'[^{label}]: *{book}*, PDF {pages}: "{quote}"'


def problems_of(text, catalog):
    return [(p.note, p.problem) for p in check_quotes(text, catalog).problems]


def test_r1_two_good_footnotes(catalog):
    text = "\n".join(
        [
            "Leases expire[^1] and clocks drift[^2].",
            "",
            note("A lease is a lock with a timeout."),
            note("Clocks drift.", pages="page 2", label="2"),
        ]
    )
    assert check_quotes(text, catalog) == Report(checked=2, problems=())


def test_r2_no_footnote(catalog):
    assert check_quotes("Plain text.", catalog) == Report(checked=0, problems=())


def test_r3_quote_on_another_page(catalog):
    text = note("whose lease has expired.", pages="page 4")
    assert check_quotes(text, catalog).problems == (Problem("1", NOT_FOUND),)


def test_r4_quote_across_two_pages(catalog):
    text = note("from a client whose lease has expired.", pages="pages 4-5")
    assert problems_of(text, catalog) == []


@pytest.mark.parametrize(
    ("quote", "pages"),
    [
        ("whose lease has\texpired.", "page 5"),
        ("Example: the file server", "page 5"),
        ("Exam-ple: the ﬁle", "page 5"),
        ("the file server’s", "page 5"),
        ('the file server\'s "epoch" number.', "page 5"),
        ("with a timeout. The holder must", "page 1"),
    ],
)
def test_r5_layout_differences(catalog, quote, pages):
    assert problems_of(note(quote, pages=pages), catalog) == []


def test_r6_changed_word_or_case(catalog):
    text = "\n".join(
        [
            note("A lease is a key with a timeout."),
            note("a lease is a lock", label="2"),
        ]
    )
    assert problems_of(text, catalog) == [("1", NOT_FOUND), ("2", NOT_FOUND)]


@pytest.mark.parametrize("dots", ["...", "....", "…"])
def test_r7_parts_in_order(catalog, dots):
    assert problems_of(note(f"A lease is {dots} must renew it."), catalog) == []


def test_r8_parts_in_the_other_order(catalog):
    text = note("must renew it. ... A lease is")
    assert problems_of(text, catalog) == [("1", NOT_FOUND)]


def test_r9_spaces_in_the_cited_book(catalog):
    text = note("A lease is a lock", book="System Design Interview")
    assert problems_of(text, catalog) == []


def test_r10_part_of_two_names(make_catalog):
    catalog = make_catalog("Data Book, 2nd Edition", "Data Book (2017)")
    text = note("A lease", book="Data Book")
    expected = "several books match: Data Book (2017); Data Book, 2nd Edition"
    assert problems_of(text, catalog) == [("1", expected)]


def test_r11_equal_name_wins(make_catalog):
    catalog = make_catalog("Data Book")
    other = [Piece(0, 1, 0, "Quorums overlap.")]
    catalog.add("big.pdf", "Big Data Book", "hashbig", None, 299, other)
    assert problems_of(note("A lease", book="data book"), catalog) == []


@pytest.mark.parametrize("book", ["No Such Book", "?! -"])
def test_r12_no_such_book(catalog, book):
    text = note("A lease", book=book)
    assert problems_of(text, catalog) == [("1", f"no such book: {book}")]


@pytest.mark.parametrize(
    ("pages", "cited"),
    [("page 0", "0"), ("pages 5-4", "5-4"), ("page 300", "300"), ("pages 298-300", "298-300")],
)
def test_r13_no_such_pages(catalog, pages, cited):
    text = note("A lease", pages=pages)
    assert problems_of(text, catalog) == [("1", f"no such pages: {cited}")]


@pytest.mark.parametrize(
    "rest",
    [
        " https://example.com/page",
        " *SystemDesignInterview*, PDF page 1",
        ' *SystemDesignInterview*, PDF page -1: "A lease"',
        ' *SystemDesignInterview*, PDF page 4.5: "A lease"',
        ' *SystemDesignInterview*, PDF page iv: "A lease"',
        ' *SystemDesignInterview*, PDF pages 4–5: "A lease"',
        ' *SystemDesignInterview*, PDF page ١: "A lease"',
        ' *SystemDesignInterview*, PDF page 1: "A lease" and more',
        ' **, PDF page 1: "A lease"',
        ' *SystemDesignInterview*, PDF page 1: ""',
        ' *SystemDesignInterview*, PDF page 1: " - ... … "',
    ],
)
def test_r14_unknown_shape(catalog, rest):
    assert problems_of(f"[^1]:{rest}", catalog) == [("1", "unknown shape")]


def test_r15_reference_without_definition(catalog):
    report = check_quotes("A claim[^3].", catalog)
    assert report == Report(checked=0, problems=(Problem("3", "no definition"),))


def test_r16_defined_twice(catalog):
    text = "\n".join([note("A lease", label="2"), note("not there", label="2")])
    assert check_quotes(text, catalog) == Report(1, (Problem("2", "defined twice"),))


def test_r17_code_is_ignored(catalog):
    text = "\n".join(
        [
            "Write `[^7]` or ``a ` [^8]`` for a footnote.",
            "  ````md",
            "A claim[^3].",
            note("not there", label="4"),
            "```",
            "````  ",
            "~~~",
            "[^5]",
        ]
    )
    assert check_quotes(text, catalog) == Report(checked=0, problems=())


def test_r18_figure_description_is_not_page_text(catalog):
    book = catalog.books()[0]
    catalog.add_figure(book.id, 1, "A diagram of the quorum.", [1.0])
    catalog.add_figure(book.id, 3, "A diagram of the ring.", [1.0])
    text = "\n".join(
        [
            note("A diagram of the quorum."),
            note("A diagram of the ring.", pages="page 3", label="2"),
        ]
    )
    assert problems_of(text, catalog) == [("1", NOT_FOUND), ("2", NOT_FOUND)]


def test_r25_two_equal_names(make_catalog):
    catalog = make_catalog("data-book", "Data Book")
    text = note("A lease", book="Data Book")
    assert problems_of(text, catalog) == [("1", "several books match: Data Book; data-book")]


def test_r26_quote_marks_inside_the_quote(catalog):
    text = note('We call this "clock skew" in practice.', pages="page 2")
    assert problems_of(text, catalog) == []


def test_r27_book_fault_comes_before_page_fault(catalog):
    text = note("A lease", pages="page 0", book="No Such Book")
    assert problems_of(text, catalog) == [("1", "no such book: No Such Book")]


def test_order_follows_first_appearance(catalog):
    text = "\n".join(["B[^b] then A[^a].", note("x", label="a"), note("x", label="a")])
    assert problems_of(text, catalog) == [
        ("b", "no definition"),
        ("a", NOT_FOUND),
        ("a", "defined twice"),
    ]


def test_back_ticks_in_a_quote_are_kept(catalog):
    assert problems_of(note("A `lease` is"), catalog) == [("1", NOT_FOUND)]


def test_parts_do_not_overlap(catalog):
    text = note("renew it. ... it.")
    assert problems_of(text, catalog) == [("1", NOT_FOUND)]


def test_a_very_long_page_number_is_no_page(catalog):
    digits = "9" * 5000
    text = note("A lease", pages=f"page {digits}")
    assert problems_of(text, catalog) == [("1", f"no such pages: {digits}")]
