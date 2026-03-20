"""LM Studio (local) LLM provider - OpenAI-compatible API."""

from typing import Any

import httpx

from .base import LLMProvider


class LMStudioProvider(LLMProvider):
    """LM Studio local LLM provider using OpenAI-compatible API."""
    
    def __init__(
        self,
        api_key: str = "lm-studio",  # LM Studio doesn't require a real key
        base_url: str = "http://localhost:1234/v1",
        model: str = "local-model",
        **kwargs: Any,
    ) -> None:
        super().__init__(api_key, base_url, model, **kwargs)
        self.base_url = base_url.rstrip("/")
    
    async def complete(
        self,
        prompt: str,
        system: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()
            
            data = response.json()
            return data["choices"][0]["message"]["content"]
    
    async def test_connection(self) -> tuple[bool, str]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Try to list models
                response = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                
                if response.status_code == 200:
                    data = response.json()
                    models = [m["id"] for m in data.get("data", [])]
                    if models:
                        return True, f"Connected to LM Studio. Models: {', '.join(models[:3])}"
                    return True, "Connected to LM Studio (no models loaded)"
                
                return False, f"LM Studio responded with status {response.status_code}"
        except httpx.ConnectError:
            return False, "LM Studio not running. Start it and load a model."
        except Exception as e:
            return False, f"LM Studio connection failed: {str(e)}"
