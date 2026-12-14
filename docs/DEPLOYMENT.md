# Deployment guide

## 1. Prerequisites
- A Copilot Studio agent with the **Web channel** enabled; copy its **Direct Line secret** (Channels → Web → Secret).
- Docker 24+ (or Python 3.12).

## 2. Configure
```bash
cp .env.example .env
```
| Variable | Required | Purpose |
|----------|----------|---------|
| `M365_DIRECT_LINE_SECRET` | **yes** | Talks to your agent. Never exposed to browsers. |
| `API_KEY` | strongly advised | Protects every `/api` route except `/api/health`. Generate: `python -c "import secrets;print(secrets.token_urlsafe(32))"` |
| `CORS_ORIGINS` | only if UI is on another domain | JSON list of allowed origins |
| `MAX_UPLOAD_MB` | no (25) | Upload size cap |
| `DEBUG` | no (false) | Verbose logs + SQL echo + auto-reload |

## 3. Run
```bash
docker compose up -d --build
curl http://localhost:8000/api/health     # agent_configured should be true
```
Data (SQLite database + uploaded files) lives in the `hld_data` volume.

## 4. Put it behind HTTPS
Terminate TLS in front of the container (Azure Front Door / Application Gateway, nginx, Caddy, or the platform's managed ingress). The app already honours `X-Forwarded-*` headers. Example Caddy:
```
hld.example.com { reverse_proxy localhost:8000 }
```

## 5. Azure options
- **Azure Container Apps**: push the image to ACR, create an app with **min = max = 1 replica**, port 8000, add `M365_DIRECT_LINE_SECRET` / `API_KEY` as secrets, mount an Azure Files share at `/app/data`.
- **App Service for Containers**: single instance, set the variables as app settings, enable persistent storage (`WEBSITES_ENABLE_APP_SERVICE_STORAGE=true`) and mount to `/app/data`.
- Prefer Key Vault references for secrets.

## 6. Operating notes
- **One instance only.** The search index is in memory and SQLite is a single-writer file. To scale out, move to PostgreSQL and a shared vector/search store first.
- **Backups:** back up the `/app/data` volume (database + originals). After a restore, call `POST /api/documents/reindex`.
- **Logs:** container stdout. Every question is also stored in the `query_logs` table.
- **Upgrades:** `docker compose up -d --build`; tables are created automatically.

## 7. Pre-go-live checklist
- [ ] `API_KEY` set; UI opened once to confirm the key prompt works
- [ ] HTTPS in front; port 8000 not public
- [ ] `/api/health` shows `agent_configured: true`
- [ ] One test upload + one test question succeed
- [ ] Volume backup scheduled
- [ ] Confirm your data policy allows excerpts of HLDs being sent to the Copilot agent in prompts

## 8. Known limits
Keyword search only; no per-user permissions (single shared API key); text-only extraction (scanned PDFs, images and diagrams are not read); legacy `.doc` is not accepted.
