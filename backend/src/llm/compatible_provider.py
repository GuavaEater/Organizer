"""Generic OpenAI-compatible endpoint provider."""

from typing import Any

import httpx

from .base import LLMProvider


class CompatibleProvider(LLMProvider):
    """
    Generic OpenAI-compatible API provider.
    Works with any service that implements the OpenAI chat completions API.
    """
    
    def __init__(
        self,
        api_key: str = "",
        base_url: str = "",
        model: str = "gpt-4o",
        **kwargs: Any,
    ) -> None:
        super().__init__(api_key, base_url, model, **kwargs)
        self.base_url = base_url.rstrip("/") if base_url else ""
    
    async def complete(
        self,
        prompt: str,
        system: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        if not self.base_url:
            raise ValueError("base_url is required for compatible provider")
        
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                headers=headers,
            )
            response.raise_for_status()
            
            data = response.json()
            return data["choices"][0]["message"]["content"]
    
    async def test_connection(self) -> tuple[bool, str]:
        if not self.base_url:
            return False, "base_url is required"
        
        try:
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            async with httpx.AsyncClient(timeout=15.0) as client:
                # Try models endpoint first
                try:
                    response = await client.get(
                        f"{self.base_url}/models",
                        headers=headers,
                    )
                    if response.status_code == 200:
                        return True, f"Connected to {self.base_url}"
                except Exception:
                    pass
                
                # Fall back to a minimal completion test
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    json={
                        "model": self.model,
                        "messages": [{"role": "user", "content": "Say 'OK'"}],
                        "max_tokens": 5,
                    },
                    headers=headers,
                )
                
                if response.status_code == 200:
                    return True, f"Connected to {self.base_url}"
                else:
                    return False, f"Endpoint returned status {response.status_code}"
        except httpx.ConnectError:
            return False, f"Could not connect to {self.base_url}"
        except Exception as e:
            return False, f"Connection failed: {str(e)}"
