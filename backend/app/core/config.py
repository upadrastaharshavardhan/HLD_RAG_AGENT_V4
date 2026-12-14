from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent.resolve()


class Settings(BaseSettings):
    # --- Microsoft 365 Copilot Studio (the only required setting) ---
    m365_direct_line_secret: str = Field(default="", alias="M365_DIRECT_LINE_SECRET")
    m365_direct_line_endpoint: str = Field(
        default="https://directline.botframework.com/v3/directline",
        alias="M365_DIRECT_LINE_ENDPOINT",
    )

    # --- App ---
    app_name: str = Field(default="M365 HLD Agent Platform", alias="APP_NAME")
    app_version: str = Field(default="2.2.0", alias="APP_VERSION")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    debug: bool = Field(default=False, alias="DEBUG")

    # --- Storage ---
    database_url: str = Field(
        default=f"sqlite+aiosqlite:///{PROJECT_ROOT}/data/db/hld_platform.db",
        alias="DATABASE_URL",
    )
    documents_dir: Path = Field(default=PROJECT_ROOT / "data" / "documents", alias="DOCUMENTS_DIR")

    # --- Search ---
    default_top_k: int = Field(default=8, alias="DEFAULT_TOP_K")

    # --- Effort estimation ---
    # share of a working day a person spends on project work (used for elapsed-time estimate)
    estimate_focus_factor: float = Field(default=0.7, alias="ESTIMATE_FOCUS_FACTOR")

    # --- Uploads ---
    max_upload_mb: int = Field(default=25, alias="MAX_UPLOAD_MB")
    allowed_extensions: List[str] = Field(
        default=[".pdf", ".docx", ".md", ".markdown", ".txt"], alias="ALLOWED_EXTENSIONS"
    )

    # --- Security ---
    # If API_KEY is set, every /api call (except /api/health) needs header X-API-Key.
    api_key: str = Field(default="", alias="API_KEY")
    cors_origins: List[str] = Field(
        default=["http://localhost:8000", "http://127.0.0.1:8000"], alias="CORS_ORIGINS"
    )

    class Config:
        env_file = str(PROJECT_ROOT / ".env")
        env_file_encoding = "utf-8"
        extra = "ignore"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def ensure_dirs(self):
        self.documents_dir.mkdir(parents=True, exist_ok=True)
        (PROJECT_ROOT / "data" / "db").mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
