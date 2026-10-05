import os

import aiofiles
from app.services.ingestion import ingestion_service
from fastapi import APIRouter, BackgroundTasks, File, UploadFile

router = APIRouter()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)  # noqa: B008
):
    # Save file immediately while it's open using aiofiles for async
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    
    async with aiofiles.open(file_path, "wb") as buffer:
        content = await file.read()
        await buffer.write(content)

    # Pass the PATH to the background task, not the file object
    background_tasks.add_task(ingestion_service.process_file_path, file_path, file.filename)
    
    return {"message": "File received and processing started", "filename": file.filename}
