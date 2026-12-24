from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.endpoints import chat, ingest, library, providers

app = FastAPI(title="RAG Agent API")

# Only the chat frontend may call the API from a browser. With "*", any page open in the
# browser could read the books and start uploads on this machine.
FRONTEND_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=False,  # the frontend sends no cookies
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    # The passages an answer was given and what was searched, read by the chat UI.
    expose_headers=["X-Sources", "X-Searched-For"],
)

# Routes
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
app.include_router(ingest.router, prefix="/api/ingest", tags=["ingest"])
app.include_router(providers.router, prefix="/api/providers", tags=["providers"])
app.include_router(library.router, prefix="/api/library", tags=["library"])


@app.get("/")
async def root():
    return {"message": "RAG Agent API is running"}
