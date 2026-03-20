"""
Organizer Backend Entry Point.
Launches the FastAPI server and writes the port to a temp file for Electron to read.
"""

import socket
import sys
import tempfile
from pathlib import Path


def find_free_port() -> int:
    """Find a free port to bind the server to."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def write_port_file(port: int) -> Path:
    """Write the port number to a temp file for Electron to read."""
    port_file = Path(tempfile.gettempdir()) / "organizer_port.txt"
    port_file.write_text(str(port))
    return port_file


def main() -> None:
    """Main entry point for the backend server."""
    import uvicorn
    
    from backend.src.db import init_db
    
    # Initialize database
    init_db()
    
    # Find a free port
    port = find_free_port()
    port_file = write_port_file(port)
    
    print(f"Starting Organizer backend on http://127.0.0.1:{port}")
    print(f"Port file written to: {port_file}")
    
    # Run the server
    uvicorn.run(
        "backend.src.api:app",
        host="127.0.0.1",
        port=port,
        log_level="info",
        reload=False,
    )


if __name__ == "__main__":
    main()
