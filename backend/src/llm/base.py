"""
Abstract base class for LLM providers.
All providers must implement the complete() method.
"""

from abc import ABC, abstractmethod
from typing import Any, Optional


class LLMProvider(ABC):
    """Base class for LLM providers."""
    
    def __init__(
        self,
        api_key: str = "",
        base_url: str = "",
        model: str = "",
        **kwargs: Any,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.extra = kwargs
    
    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """
        Generate a completion for the given prompt.
        
        Args:
            prompt: The user prompt/message
            system: Optional system prompt
            temperature: Sampling temperature (0-1)
            max_tokens: Maximum tokens in response
        
        Returns:
            The generated text response
        """
        pass
    
    @abstractmethod
    async def test_connection(self) -> tuple[bool, str]:
        """
        Test if the provider is properly configured and reachable.
        
        Returns:
            Tuple of (success: bool, message: str)
        """
        pass
    
    def get_name(self) -> str:
        """Get the provider name."""
        return self.__class__.__name__.replace("Provider", "")
