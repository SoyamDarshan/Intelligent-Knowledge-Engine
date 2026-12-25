import json  # noqa: I001 baseline
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.services.bookstore.errors import StoreUnavailable
from app.services.bookstore.library import Library, context_prompt, shared_library, sources
from app.services.follow_up import recent_turns, standalone_question
from app.services.llm import PROVIDER_TO_LITELLM, get_llm_response, get_provider_catalog

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    history: list[dict[str, str]] = []
    model: str | None = None
    provider: str = "ollama"  # ollama, openai, anthropic, gemini
    use_rag: bool = True


async def _answer(request: ChatRequest, prompt: str) -> AsyncGenerator[str, None]:
    try:
        async for chunk in get_llm_response(
            prompt, recent_turns(request.history), request.provider, request.model
        ):
            yield chunk
    except Exception as error:  # the status line is already sent; say it in the text instead
        yield f"\n\n**The model failed:** {error}"


@router.post("/")
async def chat(request: ChatRequest, library: Library = Depends(shared_library)):  # noqa: B008 baseline
    if request.provider not in PROVIDER_TO_LITELLM:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {request.provider}")
    found = []
    searched_for = request.message
    if request.use_rag:
        searched_for = await standalone_question(
            request.message, request.history, request.provider, request.model
        )
        try:
            found = await run_in_threadpool(library.search, searched_for)
        except StoreUnavailable as error:
            raise HTTPException(
                status_code=503, detail=f"book store unavailable: {error}"
            ) from error
    # ASCII-only JSON, so book names and questions survive as HTTP headers.
    headers = {"X-Sources": json.dumps(sources(found))}
    if searched_for != request.message:
        headers["X-Searched-For"] = json.dumps(searched_for)
    return StreamingResponse(
        _answer(request, context_prompt(request.message, found)),
        media_type="text/event-stream",
        headers=headers,
    )


@router.get("/providers")
async def list_providers():
    """Get available LLM providers and their capabilities."""
    return get_provider_catalog()
