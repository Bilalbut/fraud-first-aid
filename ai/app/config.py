"""Reads the settings from ai/.env into one object."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

AI_FOLDER = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # Real environment variables win over the .env file.
    model_config = SettingsConfigDict(env_file=AI_FOLDER / ".env", extra="ignore")

    ollama_base_url: str = "http://127.0.0.1:11434"
    chat_model: str = "qwen3.5:9b"
    embed_model: str = "qwen3-embedding:0.6b"

    rules_file: Path = AI_FOLDER / "data" / "rules.json"
    raw_folder: Path = AI_FOLDER / "data" / "raw"
    chroma_folder: Path = AI_FOLDER / "var" / "chroma"
    banks_file: Path = AI_FOLDER / "data" / "banks.json"
    cases_file: Path = AI_FOLDER / "var" / "cases.db"
    inbox_folder: Path = AI_FOLDER / "var" / "inbox"
    smtp_port: int = 8025  # the fake bank inbox on this computer
    summary_hour: int = 18  # the day-end summary is saved after this hour
    log_file: Path = AI_FOLDER / "var" / "steps.log"


settings = Settings()
