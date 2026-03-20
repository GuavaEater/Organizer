# Organizer

> **Disclaimer:** This project was built with the assistance of Claude Opus 4.5, an AI assistant by Anthropic.

An intelligent email processing and task management application for Windows 11.

## How It Was Built

Organizer was developed through an iterative AI-assisted process. The architecture combines a **Python FastAPI backend** with an **Electron frontend**. Key design decisions included:

- **Outlook Integration** via COM/MAPI for direct email access (no cloud Graph API required)
- **Multi-provider LLM support** (OpenAI, Anthropic, Azure, Ollama, LM Studio, GitHub Copilot+)
- **Two-stage AI pipeline**: emails are first triaged for relevance, then actionable tasks are extracted
- **In-app task management** with Windows toast notifications for reminders
- **SQLite storage** with Fernet-encrypted API keys

The project uses PyInstaller and electron-builder for portable Windows distribution.

## Quick Start

**Requirements:** Windows 11, Microsoft Outlook (desktop), Python 3.10+, Node.js 18+

```bash
# Install dependencies
pip install -e ".[dev]"
npm install

# Run development mode
python backend/src/main.py   # Terminal 1: Start backend
npm start                     # Terminal 2: Launch Electron UI
```

## Configuration

1. Open Settings in the app
2. Select your LLM provider and add API key (or use local Ollama/LM Studio)
3. Add key people and keywords for email prioritization
4. Start email polling or manually trigger a scan

## License

CC BY-NC 4.0 — Free for personal use. Commercial use requires written permission.
