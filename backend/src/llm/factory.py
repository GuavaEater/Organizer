"""LLM provider factory - instantiates the correct provider based on config."""

from typing import Any

from backend.src.config import LLMSettings, get_config

from .base import LLMProvider


def get_provider(
    provider_name: str | None = None,
    settings: LLMSettings | None = None,
) -> LLMProvider:
    """
    Get an LLM provider instance.
    
    Args:
        provider_name: Provider name (e.g., "openai", "anthropic"). 
                      If None, uses the configured default.
        settings: Provider settings. If None, uses settings from config.
    
    Returns:
        An initialized LLMProvider instance.
    """
    config = get_config()
    
    if provider_name is None:
        provider_name = config.llm_provider
    
    if settings is None:
        settings = config.llm_settings.get(provider_name, LLMSettings())
    
    # Import providers lazily to avoid circular imports
    provider_map: dict[str, type[LLMProvider]] = {}
    
    if provider_name == "openai":
        from .openai_provider import OpenAIProvider
        provider_map["openai"] = OpenAIProvider
    elif provider_name == "anthropic":
        from .anthropic_provider import AnthropicProvider
        provider_map["anthropic"] = AnthropicProvider
    elif provider_name == "azure":
        from .azure_openai_provider import AzureOpenAIProvider
        provider_map["azure"] = AzureOpenAIProvider
    elif provider_name == "ollama":
        from .ollama_provider import OllamaProvider
        provider_map["ollama"] = OllamaProvider
    elif provider_name == "lmstudio":
        from .lmstudio_provider import LMStudioProvider
        provider_map["lmstudio"] = LMStudioProvider
    elif provider_name == "github_copilot":
        from .github_copilot_provider import GitHubCopilotProvider
        provider_map["github_copilot"] = GitHubCopilotProvider
    elif provider_name == "compatible":
        from .compatible_provider import CompatibleProvider
        provider_map["compatible"] = CompatibleProvider
    else:
        raise ValueError(f"Unknown LLM provider: {provider_name}")
    
    provider_class = provider_map[provider_name]
    
    return provider_class(
        api_key=settings.api_key,
        base_url=settings.base_url,
        model=settings.model,
        **settings.extra,
    )


async def test_provider(
    provider_name: str | None = None,
    settings: LLMSettings | None = None,
) -> tuple[bool, str]:
    """Test a provider's connection."""
    try:
        provider = get_provider(provider_name, settings)
        return await provider.test_connection()
    except Exception as e:
        return False, f"Failed to initialize provider: {str(e)}"
