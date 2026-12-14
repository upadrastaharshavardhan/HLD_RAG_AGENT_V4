"""Chat orchestration v2 – local hybrid context + M365 Agent."""
import uuid
import re
import logging
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.services.m365_agent import get_agent_client
from backend.app.services.document_service import hybrid_search
from backend.app.models.document import QueryLog
from backend.app.models.schemas import ChatRequest, ChatResponse, ChunkHit
from backend.app.core.config import settings
from backend.app.services.estimator import (
    build_estimation_prompt, is_estimation_question, parse_estimate,
)

logger = logging.getLogger(__name__)


def extract_sources(answer: str) -> List[str]:
    patterns = [
        r"[\w\-\.]+\.(?:pdf|docx?|md|txt)",
        r"(?:Source|Document|File)\s*[:\-]\s*([^\n,;]+)",
    ]
    found = set()
    for pat in patterns:
        for m in re.finditer(pat, answer, re.IGNORECASE):
            val = m.group(0) if m.lastindex is None else m.group(1)
            val = val.strip().strip("[]()\"'")
            if len(val) > 3:
                found.add(val)
    return sorted(list(found))[:12]


def build_augmented_question(question: str, hits: List[dict]) -> str:
    """Optionally prepend local context so the M365 agent has extra grounding signals."""
    if not hits:
        return question

    context_parts = []
    for i, h in enumerate(hits[:5], 1):
        src = h.get("filename") or "unknown"
        ver = h.get("version") or ""
        sec = h.get("section_title") or ""
        preview = h.get("content_preview", "")[:300]
        context_parts.append(
            f"[{i}] {src} {ver} {sec}\n{preview}"
        )

    context_block = "\n\n".join(context_parts)
    return (
        f"Local knowledge base context (use if relevant):\n"
        f"{context_block}\n\n"
        f"User question: {question}"
    )


async def handle_chat(db: AsyncSession, req: ChatRequest) -> ChatResponse:
    agent = get_agent_client()
    query_id = str(uuid.uuid4())
    local_hits_raw = []
    local_hits_models: List[ChunkHit] = []
    mode = req.mode if req.mode != "auto" else ("estimate" if is_estimation_question(req.question) else "answer")
    estimate = None

    if not agent.is_configured:
        return ChatResponse(
            answer=(
                "M365 Agent is not configured.\n\n"
                "Set `M365_DIRECT_LINE_SECRET` in your `.env` file "
                "(Copilot Studio → Channels → Web → Direct Line Secret)."
            ),
            query_id=query_id,
            success=False,
            version=settings.app_version,
        )

    try:
        # Local hybrid retrieval for context + UI
        if req.include_local_context:
            local_hits_raw = await hybrid_search(
                db, req.question, top_k=settings.default_top_k
            )
            local_hits_models = [ChunkHit(**h) for h in local_hits_raw]

        if mode == "estimate":
            question_to_agent = build_estimation_prompt(req.question, local_hits_raw, req.team_size)
        else:
            question_to_agent = (
                build_augmented_question(req.question, local_hits_raw)
                if local_hits_raw
                else req.question
            )

        answer, conversation_id, latency_ms = await agent.ask(
            question=question_to_agent,
            conversation_id=req.conversation_id,
            user_id=req.user_id or "user",
        )
        if mode == "estimate":
            answer, estimate = parse_estimate(answer, req.team_size)
        sources = extract_sources(answer)
        # Also surface filenames from local hits
        for h in local_hits_raw:
            if h.get("filename") and h["filename"] not in sources:
                sources.append(h["filename"])

        log = QueryLog(
            query_id=query_id,
            user_id=req.user_id,
            session_id=req.session_id,
            question=req.question,
            answer=answer,
            sources=sources,
            local_hits=local_hits_raw,
            conversation_id=conversation_id,
            latency_ms=latency_ms,
            success=True,
        )
        db.add(log)
        await db.commit()

        return ChatResponse(
            answer=answer,
            sources=sources,
            local_hits=local_hits_models,
            conversation_id=conversation_id,
            query_id=query_id,
            latency_ms=latency_ms,
            success=True,
            mode=mode,
            estimate=estimate,
            version=settings.app_version,
        )

    except Exception as e:
        logger.exception("Chat failed")
        log = QueryLog(
            query_id=query_id,
            user_id=req.user_id,
            session_id=req.session_id,
            question=req.question,
            success=False,
            error_message=str(e),
        )
        db.add(log)
        await db.commit()
        return ChatResponse(
            answer=f"Error communicating with the M365 Agent: {str(e)}",
            query_id=query_id,
            success=False,
            version=settings.app_version,
        )