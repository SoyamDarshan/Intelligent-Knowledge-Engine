"""Behaviour shared by every settings class."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class SettingsBase(BaseSettings):
    """Reads the process environment and a local .env file.

    ``extra="ignore"`` is required: one .env file feeds all the settings classes, so each
    class must skip the keys that belong to the others. The cost is that a misspelt variable
    name is silently ignored; the values are validated, the names are not.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )
