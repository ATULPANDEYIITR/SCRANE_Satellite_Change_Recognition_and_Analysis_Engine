"""Local web-workbench launcher."""
from __future__ import annotations
import os
import uvicorn

def main() -> None:
    host = os.getenv("SCRANE_HOST", "127.0.0.1")
    port = int(os.getenv("SCRANE_PORT", "8000"))
    if not 1 <= port <= 65535:
        raise SystemExit("SCRANE_PORT must be between 1 and 65535")
    uvicorn.run("scrane.api:app", host=host, port=port, log_level=os.getenv("SCRANE_LOG_LEVEL", "info"), reload=False)

if __name__ == "__main__":
    main()
