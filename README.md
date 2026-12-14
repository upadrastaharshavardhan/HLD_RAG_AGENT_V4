# M365 HLD Agent Platform – Business Overview

> **In one sentence:** a company chat assistant that answers questions about your High-Level Design (HLD) documents by combining a fast local document library with your own Microsoft 365 Copilot agent.

*Companion files: `how-it-works-simulator.html` (interactive walkthrough), `DEPLOYMENT.md` and the technical `README.md`.*

---

## 1. The problem

High-Level Design documents describe how systems fit together: which service calls which, how payments fail over, how inventory is synchronised. They are essential, but in most organisations:

| Pain | What it costs |
|------|---------------|
| Documents are scattered across SharePoint, email and shared drives | People waste time finding the right file |
| Several versions exist (v1.0, v2.1, v3.0) | Teams act on outdated designs |
| Documents are long and technical | New joiners and non-architects avoid reading them |
| Answers live in a few experts' heads | Experts are interrupted constantly; knowledge walks out the door |

## 2. The solution

A web chat where anyone types a question in plain English, for example *"How does the ordering service handle payment failures?"*, and receives an answer **with the names of the documents it came from**.

It works by combining two things:

1. **Local document library (the "filing room").** Every uploaded HLD is read, cut into small sections and indexed for instant keyword search. It also remembers the version, system and component of each document.
2. **Microsoft 365 Copilot Studio agent (the "expert").** Your own agent, already connected to SharePoint, does the reasoning and writes the answer.

The platform is the **coordinator** between the user, the library and the agent.

---

## 3. How it works – the big picture

```
 ┌──────────┐   question   ┌────────────────┐  search   ┌───────────────┐
 │   You    │ ───────────► │    Platform    │ ────────► │ Local library │
 │ (browser)│              │ (backend API)  │ ◄──────── │ (docs+search) │
 └──────────┘              └───────┬────────┘ best      └───────────────┘
      ▲                            │          passages
      │  answer + sources          │ question + passages
      │                            ▼
      │                    ┌────────────────┐
      └─────────────────── │ M365 Copilot   │  reads SharePoint,
                           │ agent          │  writes the answer
                           └────────────────┘
```

### Journey A – Asking a question

| Step | What happens | In plain words |
|------|--------------|----------------|
| 1 | You type a question in the chat | Like messaging a colleague |
| 2 | Platform checks the agent is connected | If the secret key is missing, you get a clear "how to fix" message |
| 3 | Local library finds the best matching sections | Fast keyword search across all uploaded documents |
| 4 | Platform attaches up to 5 short excerpts to your question | Gives the agent a head start |
| 5 | Prompt is sent to the Copilot agent via Direct Line | Platform waits for the reply and retries if the network hiccups |
| 6 | Agent reasons over SharePoint and writes the answer | **The intelligence lives here** |
| 7 | Platform extracts the source file names and logs everything | Audit trail: question, answer, sources, response time |
| 8 | You see the answer, sources, local matches and latency | You can open the cited documents to verify |

### Journey B – Adding a document

| Step | What happens |
|------|--------------|
| 1 | User uploads a PDF, Word, Markdown or text file |
| 2 | File type and size are checked, the name is cleaned, exact duplicates are detected, the file is saved |
| 3 | Text is extracted (PDF via pypdf, Word via python-docx, MD/TXT as-is) |
| 4 | Version, system and component are guessed from the file name (can be overridden) |
| 5 | Text is split by headings into ~1,100-character sections with 200-character overlap |
| 6 | Document and section records are stored, with a SHA-256 fingerprint of the file |
| 7 | Search index is rebuilt; the document is searchable immediately |

> **Tip for teams:** name files like `Ordering_Service_HLD_v2.1.docx`. The platform reads the version (`2.1`), component (`ordering`) and system (`Order Management`) from the name automatically.

---

### Journey C – Estimating effort

Ask *"How much effort to add Apple Pay as a payment option?"* (or tick **Estimate effort**). The flow is the same as Journey A with three differences:

1. The platform wraps the question in an **estimation brief**: summarise, list impacted components with HLD citations, break the work into items, state assumptions and risks, give a confidence level, and propose best / likely / worst-case **person-days** per item.
2. The platform **does the arithmetic itself**: expected effort per item = (best + 4 × likely + worst) ÷ 6 (the PERT three-point method), then the total, a likely range (± 1 standard deviation) and a split by role. If you enter a team size it also shows approximate elapsed weeks, assuming even parallel work and a 70% focus factor (configurable).
3. The chat shows a table of items and totals next to the written explanation.

> **Read estimates as a starting point.** The numbers rest on what the HLDs and the agent know. They are a structured first view to challenge in planning, not a commitment. If the agent does not return numbers, you still get the written analysis and no table.

## 4. Who benefits

| Role | Value |
|------|-------|
| Solution architects | Quickly check existing designs before writing new ones |
| Developers and testers | Get design answers without waiting for an architect |
| New joiners | Learn the landscape by asking questions |
| Project and programme managers | Find which system or component owns a capability |
| Governance and audit | Query log shows who asked what and which documents were cited |

## 5. Business benefits

- **Faster answers:** minutes of searching become a single question.
- **Less expert interruption:** common questions are answered without a meeting.
- **Version awareness:** every section carries its document version, so the version in play is visible.
- **Traceability:** answers list their source documents.
- **Security by design:** the Direct Line secret stays on the server and is never exposed to the browser.
- **Low setup effort:** the only mandatory configuration is `M365_DIRECT_LINE_SECRET`.
- **Future-ready:** the data model reserves columns for AI embeddings, so "meaning-based" search can be added without redesign.

---

## 6. Key concepts in plain language

| Term | Meaning |
|------|---------|
| **HLD** | High-Level Design document: describes system structure and interactions |
| **Chunk / section** | A small slice of a document, the unit that gets searched |
| **BM25** | A proven keyword-ranking method (the same family used by classic search engines) |
| **Hybrid search** | Keyword scoring plus metadata filters (system, component). Dense embeddings are planned, not yet active |
| **Copilot Studio agent** | Your Microsoft 365 AI assistant, grounded in SharePoint |
| **Direct Line** | Microsoft's channel that lets this platform talk to that agent |
| **Embedding** | A numeric "meaning fingerprint" of text. Column reserved for future use |
| **Audit log** | Stored record of every question, answer, sources and response time |

---

## 7. What it does today, and what it does not (honest scope)

**Does today**
- Chat with source citations, response time and the local matches shown
- Effort estimates in person-days (PERT totals, range, by-role split)
- Upload (in the web page) and index PDF / DOCX / MD / TXT; list and delete documents
- Keyword (BM25) search with system and component filters
- Duplicate detection, file-type and size limits, optional API-key protection
- Query audit log, health endpoint, re-index endpoint
- Docker packaging, automated tests, deployment guide

**Does not do yet**
- **Meaning-based search.** Local search matches words, not synonyms (embeddings are reserved but unused).
- **Memory of earlier chat turns in the prompt.** The agent keeps its own conversation, but the platform does not add history.
- **Per-user logins or permissions.** One shared API key protects the whole platform.
- **Reading diagrams, images or scanned pages.** Only text is extracted.
- **Answers independent of Copilot.** Answer quality depends on your agent's SharePoint grounding.

## 8. Security and production checklist

| Area | Status in v2.1 | Still recommended |
|------|----------------|-------------------|
| Authentication | Optional shared API key (`API_KEY`) | Entra ID sign-in for per-user access |
| CORS | Explicit allow-list only | Keep list minimal |
| Uploads | Type whitelist, size cap, cleaned names, duplicate check | Virus scanning if files come from outside |
| Data store | SQLite file on a persistent volume | PostgreSQL for multi-instance |
| Search index | In memory, rebuilt on start | Single instance only; vector store for scale |
| Secrets | `.env` / platform secrets | Azure Key Vault |
| Privacy | Excerpts are sent to the agent in the prompt | Confirm this matches your data policy |

## 9. Suggested roadmap

1. **Pilot (now):** one team, 20–50 HLDs, measure time saved and answer quality.
2. **Secure:** Entra ID sign-in, managed database.
3. **Smarter:** add embeddings (Azure OpenAI), true hybrid ranking, show highlighted passages.
4. **Connected:** auto-sync from SharePoint instead of manual upload; document-status workflow (draft / approved / retired).
5. **Insight:** dashboard of top questions, unanswered questions and stale documents.

## 10. FAQ

**Does the platform replace the Copilot agent?** No. The agent reasons and answers; the platform adds a searchable library, metadata, logging and a purpose-built chat UI.

**What if the agent is down or not configured?** The user gets a plain message explaining what is missing, and the failure is logged.

**Are answers always right?** No AI answer should be treated as final. The sources are shown so people can verify against the original document.

**Do we need to change SharePoint?** No. The agent keeps using whatever SharePoint grounding you already set up.

**What does it cost to run?** The code is open building blocks (FastAPI, SQLite). The main cost is your Microsoft 365 Copilot Studio licensing and hosting.

---

## 11. Quick start (for the technical team)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env        # set M365_DIRECT_LINE_SECRET (and API_KEY)
docker compose up -d --build # open http://localhost:8000
```

| Endpoint | Purpose |
|----------|---------|
| `POST /api/chat` | Ask the agent (with optional local context) |
| `POST /api/estimate` | Effort estimate for a task |
| `GET /api/search?q=` | Local keyword search |
| `GET /api/documents` | Document registry |
| `POST /api/documents/upload` | Upload and index a document |
| `DELETE /api/documents/{doc_id}` | Delete a document |
| `POST /api/documents/reindex` | Rebuild the search index |
| `GET /api/stats` | Counts and filter values |
| `GET /api/health` | Health and agent status |

## 12. Where things live in the code

| Business idea | File |
|---------------|------|
| Coordinating a question | `backend/app/services/chat_service.py` |
| Effort estimation prompt and maths | `backend/app/services/estimator.py` |
| Talking to the Copilot agent | `backend/app/services/m365_agent.py` |
| Library, search, file-name labelling | `backend/app/services/document_service.py` |
| Cutting documents into sections | `backend/app/services/chunker.py` |
| Reading PDF / Word / text | `backend/app/services/text_extractor.py` |
| Data model (documents, chunks, audit log) | `backend/app/models/document.py` |
| Settings | `backend/app/core/config.py`, `.env.example` |
