"""GitHub Copilot+ LLM provider."""

from typing import Any

import httpx

from .base import LLMProvider


class GitHubCopilotProvider(LLMProvider):
    """
    GitHub Copilot+ API provider.
    Uses a GitHub Personal Access Token (PAT) for authentication.
    """
    
    def __init__(
        self,
        api_key: str = "",  # GitHub PAT
        base_url: str = "https://api.githubcopilot.com",
        model: str = "gpt-4o",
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
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "Editor-Version": "vscode/1.85.0",
                    "Editor-Plugin-Version": "copilot/1.0.0",
                },
            )
            response.raise_for_status()
            
            data = response.json()
            return data["choices"][0]["message"]["content"]
    
    async def test_connection(self) -> tuple[bool, str]:
        try:
            # Test with a minimal request
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    json={
                        "model": self.model,
                        "messages": [{"role": "user", "content": "Say 'OK'"}],
                        "max_tokens": 5,
                    },
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                        "Editor-Version": "vscode/1.85.0",
                        "Editor-Plugin-Version": "copilot/1.0.0",
                    },
                )
                
                if response.status_code == 200:
                    return True, f"Connected to GitHub Copilot+ ({self.model})"
                elif response.status_code == 401:
                    return False, "Invalid GitHub PAT. Check your token permissions."
                else:
                    return False, f"GitHub Copilot+ error: {response.status_code}"
        except Exception as e:
            return False, f"GitHub Copilot+ connection failed: {str(e)}"
