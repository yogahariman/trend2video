from typing import Any, Protocol

import httpx


class LLMProvider(Protocol):
    name: str

    def complete(self, *, prompt: str, model: str | None = None, **kwargs: Any) -> str:
        ...


class ManualProvider:
    name = "manual"

    def complete(self, *, prompt: str, model: str | None = None, **kwargs: Any) -> str:
        raise RuntimeError("This task requires manual review")


class OpenRouterProvider:
    name = "openrouter"
    endpoint = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, api_key: str, timeout: float = 90.0) -> None:
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY is required")
        self.api_key = api_key
        self.timeout = timeout

    def complete(
        self,
        *,
        prompt: str,
        model: str | None = None,
        system: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 800,
        image_url: str | None = None,
        **kwargs: Any,
    ) -> str:
        if not model:
            raise ValueError("An OpenRouter model is required")

        user_content: str | list[dict[str, Any]] = prompt
        if image_url:
            user_content = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": image_url}},
            ]

        messages: list[dict[str, Any]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user_content})

        response = httpx.post(
            self.endpoint,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/trend2video",
                "X-Title": "trend2video",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=self.timeout,
        )
        if response.is_error:
            detail = response.text[:500]
            raise RuntimeError(f"OpenRouter error {response.status_code}: {detail}")

        payload = response.json()
        try:
            message = payload["choices"][0]["message"]
            content = message.get("content")
            if content:
                return content
            reasoning = message.get("reasoning")
            if reasoning:
                return reasoning
            finish_reason = payload["choices"][0].get("finish_reason")
            raise RuntimeError(
                "OpenRouter returned no text content "
                f"(finish_reason={finish_reason!r})"
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Unexpected OpenRouter response: {payload}") from exc
