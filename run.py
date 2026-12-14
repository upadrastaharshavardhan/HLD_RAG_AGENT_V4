#!/usr/bin/env python3
import sys
from pathlib import Path
ROOT = Path(__file__).parent.resolve()
sys.path.insert(0, str(ROOT))

import uvicorn
from backend.app.core.config import settings

if __name__ == "__main__":
    print(f"{settings.app_name} v{settings.app_version}")
    print(f"UI + API → http://localhost:{settings.api_port}")
    print(f"Docs     → http://localhost:{settings.api_port}/docs")
    print("Set M365_DIRECT_LINE_SECRET in .env before chatting.\n")
    uvicorn.run("backend.app.main:app", host=settings.api_host, port=settings.api_port, reload=settings.debug)