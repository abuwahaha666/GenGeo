"""Minimal LLM clients. No framework: the point is to show you understand the loop."""
from __future__ import annotations

from typing import Protocol

import os

import httpx

from .config import OPENAI_BASE_URL, settings


class ChatModel(Protocol):
    def chat(self, messages: list[dict], temperature: float = 0.0) -> str: ...


class ModelConfigurationError(ValueError):
    """The configured model endpoint cannot be used with the supplied settings."""


def _auth_headers(base_url: str, api_key: str | None = None) -> dict[str, str]:
    if not base_url:
        raise ModelConfigurationError("Set GENGEO_LLM_BASE_URL to your hosted model endpoint.")
    key = (api_key or os.getenv("GENGEO_LLM_API_KEY") or "").strip()
    if base_url == OPENAI_BASE_URL:
        key = key or os.getenv("OPENAI_API_KEY", "").strip()
        if not key:
            raise ModelConfigurationError("Set OPENAI_API_KEY before running GenGeo.")
    return {"Authorization": f"Bearer {key}"} if key else {}


class OpenAICompatibleChat:
    """Use the hosted OpenAI API or an explicitly configured compatible endpoint."""

    def __init__(self, model: str | None = None, base_url: str | None = None, api_key: str | None = None):
        self.model = model or settings.llm_model
        self.base_url = (base_url or settings.llm_base_url).rstrip("/")
        self.headers = _auth_headers(self.base_url, api_key)

    def chat(self, messages: list[dict], temperature: float = 0.0) -> str:
        payload = dict(model=self.model, messages=messages, temperature=temperature)
        if self.base_url == OPENAI_BASE_URL:
            payload["store"] = False
        r = httpx.post(
            f"{self.base_url}/chat/completions",
            headers=self.headers,
            json=payload,
            timeout=300,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


def embed(texts: list[str], model: str, base_url: str | None = None) -> list[list[float]]:
    endpoint = (base_url or settings.llm_base_url).rstrip("/")
    r = httpx.post(
        f"{endpoint}/embeddings",
        headers=_auth_headers(endpoint),
        json={"model": model, "input": texts},
        timeout=300,
    )
    r.raise_for_status()
    return [d["embedding"] for d in r.json()["data"]]


class ScriptedChat:
    """Deterministic fake model for tests: returns canned replies in order."""

    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.calls: list[list[dict]] = []

    def chat(self, messages: list[dict], temperature: float = 0.0) -> str:
        self.calls.append(messages)
        return self.replies.pop(0)
