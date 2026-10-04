"""Provider management endpoints."""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from app.services.llm import get_provider_catalog, get_llm_provider
from app.services.llm_providers.shared.factory import list_provider_catalog
from app.services.llm_providers.shared.capabilities import PROVIDER_CAPABILITIES_CATALOG

router = APIRouter()

@router.get("/")
async def get_providers():
    """Get all available providers with capabilities."""
    return list_provider_catalog()

@router.get("/{provider_id}")
async def get_provider(provider_id: str):
    """Get details for a specific provider."""
    catalog = list_provider_catalog()
    for provider in catalog["providers"]:
        if provider["id"] == provider_id:
            return provider
    raise HTTPException(status_code=404, detail=f"Provider {provider_id} not found")

@router.get("/{provider_id}/models")
async def get_provider_models(provider_id: str):
    """Get available models for a provider."""
    if provider_id not in PROVIDER_CAPABILITIES_CATALOG:
        raise HTTPException(status_code=404, detail=f"Provider {provider_id} not found")
    caps = PROVIDER_CAPABILITIES_CATALOG[provider_id]
    return {
        "provider": provider_id,
        "default_model": caps.default_model,
        "supported_model_types": [m.value for m in caps.supported_models],
    }
