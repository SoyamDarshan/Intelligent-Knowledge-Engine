"""General application settings (PROJECT_NAME, REDIS_URL)."""

from app.core.settings.base import SettingsBase


class AppSettings(SettingsBase):
    project_name: str = "RAG Agent Interface"
    redis_url: str = "redis://redis:6379/0"
