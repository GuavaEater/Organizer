"""Azure OpenAI LLM provider."""

from typing import Any

from openai import AsyncAzureOpenAI

from .base import LLMProvider


class AzureOpenAIProvider(LLMProvider):
    """Azure OpenAI API provider."""
    
    def __init__(
        self,
        api_key: str = "",
        base_url: str = "",  # Azure endpoint URL
        model: str = "gpt-4o",  # Deployment name
        **kwargs: Any,
    ) -> None:
        super().__init__(api_key, base_url, model, **kwargs)
        
        # Azure requires endpoint and api_version
        api_version = kwargs.get("api_version", "2024-02-15-preview")
        
        self._client = AsyncAzureOpenAI(
            api_key=api_key,
            azure_endpoint=base_url,
            api_version=api_version,
        )
    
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
        
        response = await self._client.chat.completions.create(
            model=self.model,  # This is the deployment name in Azure
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        return response.choices[0].message.content or ""
    
    async def test_connection(self) -> tuple[bool, str]:
        try:
            response = await self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "Say 'OK' and nothing else."}],
                max_tokens=10,
            )
            return True, f"Connected to Azure OpenAI ({self.model})"
        except Exception as e:
            return False, f"Azure OpenAI connection failed: {str(e)}"
