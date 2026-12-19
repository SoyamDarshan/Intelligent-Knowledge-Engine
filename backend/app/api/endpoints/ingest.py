"""Uploads load into the book store, the same one ``ike.py`` uses, as background jobs."""

from dataclasses import asdict  # noqa: I001 baseline

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.services.bookstore.library import Library, shared_library

router = APIRouter()


@router.post("/")
async def upload_document(
    file: UploadFile = File(...),  # noqa: B008
    library: Library = Depends(shared_library),  # noqa: B008
):
    content = await file.read()
    try:
        job_id = await run_in_threadpool(library.upload, file.filename or "", content)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    job = library.job(job_id)
    assert job is not None  # noqa: S101 baseline
    return {
        "message": "File received and processing started",
        "filename": job.filename,
        "job_id": job_id,
    }


@router.get("/{job_id}")
async def upload_status(job_id: str, library: Library = Depends(shared_library)):  # noqa: B008
    """``status`` is queued, loading, done or failed; ``report`` is the ingest report."""
    job = library.job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"no upload job {job_id}")
    return asdict(job)
