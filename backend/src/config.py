"""
Configuration module for Organizer.
Manages user settings stored in ~/.organizer/config.json with encrypted API keys.
"""

import json
import os
import platform
import secrets
from pathlib import Path
from typing import Any, Optional

from cryptography.fernet import Fernet
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

# Config directory
CONFIG_DIR = Path.home() / ".organizer"
CONFIG_FILE = CONFIG_DIR / "config.json"
KEY_FILE = CONFIG_DIR / ".key"


class LLMSettings(BaseModel):
    """Settings for a specific LLM provider."""
    api_key: str = ""
    base_url: str = ""
    model: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


class OrganizerConfig(BaseModel):
    """Main configuration schema."""
    # LLM settings
    llm_provider: str = "openai"  # openai, anthropic, azure, ollama, lmstudio, github_copilot, compatible
    llm_settings: dict[str, LLMSettings] = Field(default_factory=lambda: {
        "openai": LLMSettings(model="gpt-4o"),
        "anthropic": LLMSettings(model="claude-3-5-sonnet-20241022"),
        "azure": LLMSettings(model="gpt-4o"),
        "ollama": LLMSettings(base_url="http://localhost:11434", model="llama3.2"),
        "lmstudio": LLMSettings(base_url="http://localhost:1234/v1", model="local-model"),
        "github_copilot": LLMSettings(base_url="https://api.githubcopilot.com", model="gpt-4o"),
        "compatible": LLMSettings(model="gpt-4o"),
    })
    
    # Email triage settings
    key_people: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    
    # Outlook settings
    outlook_folders: list[str] = Field(default_factory=lambda: ["Inbox"])
    polling_interval_minutes: int = 15
    max_emails_per_run: int = 50
    
    # App settings
    auto_start_polling: bool = True
    show_notifications: bool = True


def _get_or_create_key() -> bytes:
    """Get or create the encryption key for API keys."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    if KEY_FILE.exists():
        return KEY_FILE.read_bytes()
    
    # Generate a new key
    key = Fernet.generate_key()
    
    # Try to use Windows DPAPI to protect the key file (Windows-specific)
    if platform.system() == "Windows":
        try:
            import win32crypt
            import win32api
            # Encrypt the key with DPAPI
            encrypted = win32crypt.CryptProtectData(key, "Organizer Key")
            KEY_FILE.write_bytes(encrypted)
            return key
        except ImportError:
            pass
    
    # Fallback: store key with restricted permissions
    KEY_FILE.write_bytes(key)
    try:
        os.chmod(KEY_FILE, 0o600)
    except OSError:
        pass  # Windows may not support chmod
    
    return key


def _get_fernet() -> Fernet:
    """Get the Fernet instance for encryption/decryption."""
    key = _get_or_create_key()
    # If the key was stored encrypted via DPAPI, decrypt it first
    if platform.system() == "Windows" and len(key) != 44:
        try:
            import win32crypt
            key = win32crypt.CryptUnprotectData(key)[1]
        except ImportError:
            pass
    return Fernet(key)


def encrypt_value(value: str) -> str:
    """Encrypt a sensitive value."""
    if not value:
        return value
    fernet = _get_fernet()
    return fernet.encrypt(value.encode()).decode()


def decrypt_value(value: str) -> str:
    """Decrypt a sensitive value."""
    if not value:
        return value
    try:
        fernet = _get_fernet()
        return fernet.decrypt(value.encode()).decode()
    except Exception:
        # If decryption fails, return as-is (might be plaintext from old config)
        return value


def _encrypt_config(config: dict[str, Any]) -> dict[str, Any]:
    """Encrypt sensitive fields in config before saving."""
    config = config.copy()
    if "llm_settings" in config:
        llm_settings = {}
        for provider, settings in config["llm_settings"].items():
            settings = settings.copy() if isinstance(settings, dict) else settings.model_dump()
            if settings.get("api_key"):
                settings["api_key"] = encrypt_value(settings["api_key"])
            llm_settings[provider] = settings
        config["llm_settings"] = llm_settings
    return config


def _decrypt_config(config: dict[str, Any]) -> dict[str, Any]:
    """Decrypt sensitive fields in config after loading."""
    config = config.copy()
    if "llm_settings" in config:
        llm_settings = {}
        for provider, settings in config["llm_settings"].items():
            settings = settings.copy()
            if settings.get("api_key"):
                settings["api_key"] = decrypt_value(settings["api_key"])
            llm_settings[provider] = settings
        config["llm_settings"] = llm_settings
    return config


def load_config() -> OrganizerConfig:
    """Load configuration from disk."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    if not CONFIG_FILE.exists():
        return OrganizerConfig()
    
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        data = _decrypt_config(data)
        return OrganizerConfig.model_validate(data)
    except Exception as e:
        print(f"Warning: Could not load config, using defaults: {e}")
        return OrganizerConfig()


def save_config(config: OrganizerConfig) -> None:
    """Save configuration to disk."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    data = config.model_dump()
    data = _encrypt_config(data)
    
    CONFIG_FILE.write_text(
        json.dumps(data, indent=2),
        encoding="utf-8",
    )


def update_config(**kwargs: Any) -> OrganizerConfig:
    """Update specific configuration fields."""
    config = load_config()
    
    for key, value in kwargs.items():
        if hasattr(config, key):
            setattr(config, key, value)
    
    save_config(config)
    return config


def get_current_llm_settings() -> tuple[str, LLMSettings]:
    """Get the currently active LLM provider and its settings."""
    config = load_config()
    provider = config.llm_provider
    settings = config.llm_settings.get(provider, LLMSettings())
    return provider, settings


# Singleton config instance for the app
_config: Optional[OrganizerConfig] = None


def get_config() -> OrganizerConfig:
    """Get the global config instance (cached)."""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def reload_config() -> OrganizerConfig:
    """Reload config from disk."""
    global _config
    _config = load_config()
    return _config
