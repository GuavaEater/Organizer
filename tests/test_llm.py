"""
Tests for LLM provider factory and providers.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from backend.src.llm.base import LLMProvider
from backend.src.llm.factory import get_provider


class TestLLMFactory:
    """Tests for the LLM provider factory."""
    
    def test_get_openai_provider(self):
        """Test getting an OpenAI provider."""
        with patch('backend.src.llm.factory.get_config') as mock_config:
            mock_config.return_value = MagicMock(
                llm_provider='openai',
                llm_settings={
                    'openai': MagicMock(
                        api_key='test-key',
                        base_url='',
                        model='gpt-4o',
                        extra={},
                    )
                }
            )
            
            provider = get_provider('openai')
            
            assert provider is not None
            assert provider.model == 'gpt-4o'
    
    def test_get_ollama_provider(self):
        """Test getting an Ollama provider."""
        with patch('backend.src.llm.factory.get_config') as mock_config:
            mock_config.return_value = MagicMock(
                llm_provider='ollama',
                llm_settings={
                    'ollama': MagicMock(
                        api_key='',
                        base_url='http://localhost:11434',
                        model='llama3.2',
                        extra={},
                    )
                }
            )
            
            provider = get_provider('ollama')
            
            assert provider is not None
            assert provider.base_url == 'http://localhost:11434'
            assert provider.model == 'llama3.2'
    
    def test_unknown_provider_raises(self):
        """Test that unknown provider raises ValueError."""
        with patch('backend.src.llm.factory.get_config') as mock_config:
            mock_config.return_value = MagicMock(
                llm_provider='unknown',
                llm_settings={}
            )
            
            with pytest.raises(ValueError, match="Unknown LLM provider"):
                get_provider('unknown')


class TestOllamaProvider:
    """Tests for the Ollama provider."""
    
    @pytest.mark.asyncio
    async def test_complete(self):
        """Test completion with mocked HTTP."""
        from backend.src.llm.ollama_provider import OllamaProvider
        
        provider = OllamaProvider(
            base_url='http://localhost:11434',
            model='llama3.2',
        )
        
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_response = MagicMock()
            mock_response.json.return_value = {'response': 'Test response'}
            mock_response.raise_for_status = MagicMock()
            
            mock_post.return_value.__aenter__ = AsyncMock(return_value=mock_response)
            mock_post.return_value.__aexit__ = AsyncMock(return_value=None)
            
            # Use respx or similar for proper async mocking in real tests
            # This is a simplified example


class TestCompatibleProvider:
    """Tests for the OpenAI-compatible provider."""
    
    def test_init_without_url_should_work(self):
        """Test that provider initializes without base_url."""
        from backend.src.llm.compatible_provider import CompatibleProvider
        
        provider = CompatibleProvider(
            api_key='test-key',
            model='test-model',
        )
        
        assert provider.api_key == 'test-key'
        assert provider.model == 'test-model'
