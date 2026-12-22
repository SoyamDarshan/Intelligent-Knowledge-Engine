"""Make one figure record (version 4): pointing text and picture from the PDF, a label from the model.

The model is asked only for the label. The pointing text is cut from the book's own text, the
picture is saved from the PDF, and neither depends on how well a small model reads a picture.
"""

from dataclasses import dataclass
from pathlib import Path

from app.services.bookstore.extract import Book
from app.services.bookstore.figures.answer import DESCRIBED
from app.services.bookstore.figures.crops import IMAGE_DPI, save_images
from app.services.bookstore.figures.describe import Describer
from app.services.bookstore.figures.dossier import Dossier
from app.services.bookstore.figures.label import judge_label
from app.services.bookstore.figures.pages import figure_png
from app.services.bookstore.figures.text.pointing import Pointing, collect_pointing


@dataclass(frozen=True)
class Source:
    path: Path  # the PDF
    book: Book  # its page texts and printed page numbers
    data_dir: Path  # the store's data folder: pictures go below it
    folder: str  # this book's folder below it, e.g. "figures/7"


def build_dossier(describer: Describer, source: Source, page: int) -> Dossier:
    """Ask the model for the label first; a failed or empty page writes nothing to disk."""
    label = judge_label(describer.describe(figure_png(source.path, page)))
    made_with = (describer.model, describer.used_version, IMAGE_DPI)
    printed = source.book.labels[page - 1] if page - 1 < len(source.book.labels) else ""
    if label.status != DESCRIBED:
        return Dossier(Pointing((), ()), None, printed, label, made_with)
    pointing = collect_pointing(source.book.pages, source.book.labels, page)
    images = save_images(source.path, page, source.data_dir, source.folder)
    return Dossier(pointing, images, printed, label, made_with)
