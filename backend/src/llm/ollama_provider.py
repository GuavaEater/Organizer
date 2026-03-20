"""Ollama (local) LLM provider."""

from typing import Any

import httpx

from .base import LLMProvider


class OllamaProvider(LLMProvider):
    """Ollama local LLM provider."""
    
    def __init__(
        self,
        api_key: str = "",  # Not used, but kept for interface consistency
        base_url: str = "http://localhost:11434",
        model: str = "llama3.2",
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
        async with httpx.AsyncClient(timeout=120.0) as client:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            }
            
            if system:
                payload["system"] = system
            
            response = await client.post(
                f"{self.base_url}/api/generate",
                json=payload,
            )
            response.raise_for_status()
            
            data = response.json()
            return data.get("response", "")
    
    async def test_connection(self) -> tuple[bool, str]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Check if Ollama is running
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                
                data = response.json()
                models = [m["name"] for m in data.get("models", [])]
                
                if self.model in models or any(self.model in m for m in models):
                    return True, f"Connected to Ollama ({self.model})"
                else:
                    available = ", ".join(models[:5])
                    return False, f"Model '{self.model}' not found. Available: {available}"
        except httpx.ConnectError:
            return False, "Ollama not running. Start it with 'ollama serve'"
        except Exception as e:
            return False, f"Ollama connection failed: {str(e)}"
