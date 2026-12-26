"""Turns errors into short codes that are safe to show and log."""

import httpx
from ollama import ResponseError


def error_code(error: Exception) -> str:
    # httpx.ConnectTimeout means nothing answered, so it counts as "off".
    if isinstance(error, (ConnectionError, httpx.ConnectError, httpx.ConnectTimeout)):
        return "OLLAMA_OFF"
    if isinstance(error, httpx.TimeoutException):
        return "MODEL_TIMEOUT"
    if isinstance(error, ResponseError) and error.status_code == 404:
        return "MODEL_MISSING"
    # Checked by name, so the health check does not have to load ChromaDB.
    if type(error).__module__.startswith("chromadb"):
        return "DATABASE_ERROR"
    return "MODEL_ERROR"
