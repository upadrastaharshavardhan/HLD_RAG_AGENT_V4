# Changelog

## 2.2.0 – effort estimation
- New `POST /api/estimate` and automatic estimate mode in chat (wording like effort / estimate / how long)
- Agent supplies work items with optimistic / likely / pessimistic person-days; the platform computes PERT totals, range, by-role split and optional elapsed weeks (`team_size`, `ESTIMATE_FOCUS_FACTOR`)
- UI: *Estimate effort* toggle, team-size box and results table
- Simulator and business README cover the estimation flow; 5 new tests (19 total)

## 2.1.0 – deployment-ready
### Flow fixes
- Upload screen + document list/delete in the web UI (upload was API-only before)
- Search: dependency-free BM25 with punctuation-safe tokenizer; fixes zero hits on small libraries
- Direct Line client: ignores greeting/older messages, joins multi-message replies, retries polling
### Security
- Optional `API_KEY` auth, CORS wildcard removed, static path-traversal guard, security headers
- Uploads: file-type whitelist, size cap, name sanitising, unique stored name, duplicate detection (SHA-256)
### Deployment
- Dockerfile (non-root, healthcheck), docker-compose with persistent volume, CI workflow
- 14 automated tests; `DEBUG` defaults to false; removed unused dependencies and `HYBRID_ALPHA`
- Docs: README, DEPLOYMENT guide, business README, interactive simulator

## 2.0.0
Section-aware chunker, PDF/DOCX/MD/TXT extraction, BM25 search, local context in prompts, reserved embedding columns, reindex endpoint.
