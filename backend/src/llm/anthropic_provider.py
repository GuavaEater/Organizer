"""Anthropic Claude LLM provider."""

from typing import Any

from anthropic import AsyncAnthropic

from .base import LLMProvider


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API provider."""
    
    def __init__(
        self,
        api_key: str = "",
        base_url: str = "",
        model: str = "claude-3-5-sonnet-20241022",
        **kwargs: Any,
    ) -> None:
        super().__init__(api_key, base_url, model, **kwargs)
        
        client_kwargs = {"api_key": api_key}
        if base_url:
            client_kwargs["base_url"] = base_url
        
        self._client = AsyncAnthropic(**client_kwargs)
    
    async def complete(
        self,
        prompt: str,
        system: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        kwargs = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        
        if system:
            kwargs["system"] = system
        
        response = await self._client.messages.create(**kwargs)
        
        # Extract text from response
        text_parts = [
            block.text
            for block in response.content
            if hasattr(block, "text")
        ]
        return "".join(text_parts)
    
    async def test_connection(self) -> tuple[bool, str]:
        try:
            response = await self._client.messages.create(
                model=self.model,
                messages=[{"role": "user", "content": "Say 'OK' and nothing else."}],
                max_tokens=10,
            )
            return True, f"Connected to Anthropic ({self.model})"
        except Exception as e:
            return False, f"Anthropic connection failed: {str(e)}"
