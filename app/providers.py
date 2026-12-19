"""Провайдери тексту для FR-08: тестовий двійник і адаптер локальної LLM (Ollama). Мають лише метод generate."""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from collections import deque

from app.triage import Finish, ProviderUnavailable, Suggestion, first_action


class MockLLM:
    """Черга заданих відповідей; виняток у черзі піднімається одразу. Записує отримані запити."""

    def __init__(self, *responses):
        self.responses = deque(responses)
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self.responses:
            raise AssertionError("Незапланований виклик провайдера")
        response = self.responses.popleft()
        if isinstance(response, Exception):
            raise response
        return response


class OllamaProvider:
    """Опційний адаптер: POST /api/generate, stream=false, JSON Schema у format, тайм-аут 8 с, без повторів."""

    def __init__(self, model: str, url: str = "http://localhost:11434/api/generate", timeout: float = 8.0):
        self.model, self.url, self.timeout = model, url, timeout

    @staticmethod
    def _schema_for(prompt: str) -> dict:
        if "Поверни лише finish" in prompt:
            return Finish.model_json_schema()
        if "-agent]" in prompt:
            return first_action.json_schema()
        return Suggestion.model_json_schema()

    def generate(self, prompt: str) -> str:
        body = json.dumps({"model": self.model, "prompt": prompt, "stream": False, "format": self._schema_for(prompt),
                           "options": {"temperature": 0}}).encode("utf-8")
        request = urllib.request.Request(self.url, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as resp:  # nosec B310 — фіксований локальний URL
                if resp.status != 200:
                    raise ProviderUnavailable(f"HTTP {resp.status}")
                payload = json.loads(resp.read().decode("utf-8"))
        except (socket.timeout, TimeoutError) as exc:
            raise TimeoutError(str(exc)) from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (socket.timeout, TimeoutError)):
                raise TimeoutError(str(exc)) from exc
            raise ProviderUnavailable(str(exc)) from exc
        text = payload.get("response")
        if not isinstance(text, str):
            raise ProviderUnavailable("no text in response")
        return text


def provider_from_env():
    """TRIAGE_PROVIDER: disabled (типово) | llm. Режим mock задається в коді/тестах передачею MockLLM."""
    name = os.environ.get("TRIAGE_PROVIDER", "disabled").lower()
    if name == "llm":
        return OllamaProvider(os.environ.get("TRIAGE_LLM_MODEL", "qwen2.5:3b")), "llm"
    return None, "disabled"
