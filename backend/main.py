from app.api.endpoints import chat, ingest, providers
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="RAG Agent API")

# CORS Setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Sources"],  # the passages an answer was given, read by the chat UI
)

# Routes
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
app.include_router(ingest.router, prefix="/api/ingest", tags=["ingest"])
app.include_router(providers.router, prefix="/api/providers", tags=["providers"])


@app.get("/")
async def root():
    return {"message": "RAG Agent API is running"}
