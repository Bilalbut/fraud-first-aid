"""The only place that creates the chat model."""

from langchain_ollama import ChatOllama

from app.config import settings


def get_chat_model(max_tokens: int = 1024) -> ChatOllama:
    return ChatOllama(
        model=settings.chat_model,
        base_url=settings.ollama_base_url,
        temperature=0,  # the most likely answer, not a creative one
        reasoning=False,  # no hidden "thinking" text: faster and cleaner
        num_ctx=8192,  # how many tokens the model can read at once
        num_predict=max_tokens,  # the most tokens it may write
        client_kwargs={"timeout": 120},  # seconds to wait for Ollama
    )
