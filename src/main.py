"""
Organizer - Entry point for the application.

This module provides a simple launcher that starts the backend server.
For development, run this directly. For production, use the Electron app.
"""

import subprocess
import sys
from pathlib import Path


def main() -> None:
    """Launch the Organizer backend server."""
    backend_main = Path(__file__).parent.parent / "backend" / "src" / "main.py"
    
    if not backend_main.exists():
        print(f"Error: Backend not found at {backend_main}")
        sys.exit(1)
    
    print("Starting Organizer backend...")
    print(f"Backend: {backend_main}")
    print()
    
    # Run the backend
    subprocess.run([sys.executable, str(backend_main)], check=True)


if __name__ == "__main__":
    main()
