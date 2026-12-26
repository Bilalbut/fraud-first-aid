import httpx
import pytest
from chromadb.errors import InternalError
from ollama import ResponseError

from app.errors import error_code


@pytest.mark.parametrize(
    "error, code",
    [
        (ConnectionError(), "OLLAMA_OFF"),
        (httpx.ConnectError("refused"), "OLLAMA_OFF"),
        (httpx.ReadTimeout("slow"), "MODEL_TIMEOUT"),
        (ResponseError("not found", 404), "MODEL_MISSING"),
        (ResponseError("server error", 500), "MODEL_ERROR"),
        (InternalError("damaged"), "DATABASE_ERROR"),
        (ValueError(), "MODEL_ERROR"),
    ],
)
def test_error_code(error, code):
    assert error_code(error) == code
