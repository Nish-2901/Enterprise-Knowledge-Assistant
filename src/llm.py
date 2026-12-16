"""LLM factory: Google Gemini or OpenAI.

LLM_PROVIDER=auto (default) picks Gemini if GOOGLE_API_KEY is set, otherwise
OpenAI if OPENAI_API_KEY is set. Gemini's free tier means the project needs
no paid service; OpenAI is supported for those who have access.

Only the LLM runs remotely. Embeddings, BM25 and reranking stay local, and
only the few retrieved passages for each question are sent to the API.
"""
from __future__ import annotations

import os

from .schemas import LLMConfigError

DEFAULT_MODELS = {"gemini": "gemini-2.5-flash", "openai": "gpt-4o-mini"}
KEY_VARS = {"gemini": "GOOGLE_API_KEY", "openai": "OPENAI_API_KEY"}


def resolve_provider(provider: str) -> str:
    """Turn 'auto' into a concrete provider based on which API key exists."""
    provider = (provider or "auto").lower().strip()
    if provider != "auto":
        return provider
    if os.getenv("GOOGLE_API_KEY"):
        return "gemini"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    raise LLMConfigError(
        "No LLM API key found. Add GOOGLE_API_KEY (free at https://aistudio.google.com/apikey) "
        "or OPENAI_API_KEY to your .env file."
    )


def resolve_model(provider: str, model: str) -> str:
    return model.strip() if model and model.strip() else DEFAULT_MODELS[provider]


def get_llm(provider: str, model: str = "", temperature: float = 0.0):
    """Return (chat_model, 'provider/model' label)."""
    provider = resolve_provider(provider)
    if provider not in DEFAULT_MODELS:
        raise LLMConfigError(f"Unknown LLM_PROVIDER '{provider}'. Use auto, gemini or openai.")
    if not os.getenv(KEY_VARS[provider]):
        raise LLMConfigError(f"{KEY_VARS[provider]} is not set. Add it to your .env file.")
    model = resolve_model(provider, model)

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(model=model, temperature=temperature, max_retries=3, timeout=60)
    else:
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(model=model, temperature=temperature, max_retries=3, timeout=60)
    return llm, f"{provider}/{model}"


def friendly_llm_error(exc: Exception) -> str:
    """Map provider errors to a message that says what to do."""
    text = str(exc).lower()
    if any(s in text for s in ("429", "resource_exhausted", "rate limit", "quota")):
        return ("The LLM provider's rate limit or quota was reached. Wait a minute and try again. "
                "On Gemini's free tier, per-minute and per-day request limits apply.")
    if any(s in text for s in ("401", "403", "api key", "api_key", "permission", "authentication")):
        return "The API key was rejected. Check GOOGLE_API_KEY / OPENAI_API_KEY in your .env file."
    if "404" in text or ("not found" in text and "model" in text):
        return ("The model name wasn't recognised. Check LLM_MODEL in .env against the models "
                "listed for your API key.")
    if any(s in text for s in ("timeout", "timed out", "connect", "network")):
        return "The LLM provider couldn't be reached. Check your internet connection."
    return "The language model returned an error. Try again, or rephrase the question."
