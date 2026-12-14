import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.app.api.routes import public_router, router
from backend.app.core.config import settings
from backend.app.core.security import require_api_key
from backend.app.db.database import AsyncSessionLocal, init_db
from backend.app.services.document_service import rebuild_bm25
from backend.app.services.m365_agent import get_agent_client

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)
FRONTEND_DIR = (Path(__file__).parent.parent.parent / "frontend").resolve()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    await init_db()
    async with AsyncSessionLocal() as db:
        await rebuild_bm25(db)
    logger.info("M365 agent configured: %s", get_agent_client().is_configured)
    if not settings.api_key:
        logger.warning("API_KEY is not set: the API is open to anyone who can reach it")
    yield
    await get_agent_client().close()
    logger.info("Shutdown")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Corporate HLD platform: M365 Copilot Agent + local hybrid registry",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    return resp


app.include_router(public_router, prefix="/api")
app.include_router(router, prefix="/api", dependencies=[Depends(require_api_key)])

if FRONTEND_DIR.exists():

    @app.get("/")
    async def serve_frontend():
        return FileResponse(FRONTEND_DIR / "index.html")

    @app.get("/static/{file_path:path}")
    async def static_files(file_path: str):
        fp = (FRONTEND_DIR / file_path).resolve()
        if FRONTEND_DIR in fp.parents and fp.is_file():
            return FileResponse(fp)
        raise HTTPException(404, "Not found")
