FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY backend backend
COPY frontend frontend
COPY run.py .

RUN useradd --create-home --uid 1000 app \
 && mkdir -p data/db data/documents \
 && chown -R app:app /app
USER app

ENV API_HOST=0.0.0.0 API_PORT=8000 DEBUG=false \
    DATABASE_URL=sqlite+aiosqlite:////app/data/db/hld_platform.db \
    DOCUMENTS_DIR=/app/data/documents

EXPOSE 8000
VOLUME ["/app/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=4).status==200 else 1)"

# ONE worker on purpose: the search index lives in memory.
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--workers", "1"]
