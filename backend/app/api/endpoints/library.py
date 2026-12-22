"""The books beside an answer: their names, their pages, and marks on the answers."""

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from app.core.settings import settings
from app.services.book_pages import book_names, page_image
from app.services.marks import save_mark

router = APIRouter()


class Mark(BaseModel):
    question: str
    answer: str
    mark: Literal["right", "partly", "wrong"]
    sources: list[dict[str, Any]] = []


# Plain functions: FastAPI runs them in a thread, so reading files does not block the loop.
@router.get("/books")
def books() -> dict[str, list[str]]:
    return {"books": book_names(settings.books.data_dir)}


@router.get("/page")
def page(book: str, page: int) -> Response:
    image = page_image(settings.books.data_dir, book, page)
    if image is None:
        raise HTTPException(status_code=404, detail="no page image for this book and page")
    return Response(image, media_type="image/png")


@router.post("/marks", status_code=204)
def marks(mark: Mark) -> None:
    save_mark(settings.books.data_dir, mark.model_dump())
