"""Document registry + hybrid local search (v2)."""
import math
import uuid
import hashlib
import re
from collections import Counter
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Tuple
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.document import Document, DocumentChunk
from backend.app.services.text_extractor import extract_text
from backend.app.services.chunker import section_aware_chunk
from backend.app.core.config import settings
import logging

logger = logging.getLogger(__name__)

_TOKEN = re.compile(r"[a-z0-9_]+")


def tokenize(text: str) -> List[str]:
    """Lowercase word tokens; punctuation never blocks a match ("failures?" == "failures")."""
    return _TOKEN.findall((text or "").lower())


class BM25:
    """Small dependency-free BM25 (Okapi). IDF uses the +1 form so scores stay positive
    even on tiny libraries (the old rank-bm25 IDF could be <= 0 and hide every hit)."""

    def __init__(self, docs: List[List[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = [len(d) for d in docs]
        n = len(docs)
        self.avg = (sum(self.len) / n) if n else 1.0
        df: Counter = Counter()
        for t in self.tf:
            df.update(t.keys())
        self.idf = {w: math.log((n - c + 0.5) / (c + 0.5) + 1) for w, c in df.items()}

    def get_scores(self, query_tokens: List[str]) -> List[float]:
        terms = set(query_tokens)
        out = []
        for tf, dl in zip(self.tf, self.len):
            score = 0.0
            for w in terms:
                f = tf.get(w)
                if not f:
                    continue
                score += self.idf[w] * f * (self.k1 + 1) / (
                    f + self.k1 * (1 - self.b + self.b * dl / (self.avg or 1.0))
                )
            out.append(score)
        return out


# In-memory index (rebuilt on startup and after every ingest / delete).
# Single worker process only: each worker would hold its own copy.
_bm25: Optional[BM25] = None
_bm25_chunks: List[dict] = []


def extract_metadata_from_filename(filename: str) -> dict:
    name = Path(filename).stem
    meta = {
        "title": name.replace("_", " ").replace("-", " "),
        "version": None,
        "component": None,
        "system": None,
    }
    vm = re.search(r"(?:v|version[_\s-]?)(\d+(?:\.\d+)*)", name, re.IGNORECASE)
    if vm:
        meta["version"] = vm.group(1)

    keywords = [
        "ordering", "order", "payment", "billing", "inventory", "catalog",
        "customer", "onboarding", "fulfillment", "shipping", "soa", "api",
        "gateway", "auth", "identity", "notification", "crm", "erp", "oms",
        "wms", "pricing", "fraud", "invoice", "subscription",
    ]
    lower = name.lower()
    for kw in keywords:
        if kw in lower:
            meta["component"] = kw
            break

    if "soa" in lower:
        meta["system"] = "SOA"
    elif any(x in lower for x in ["oms", "order"]):
        meta["system"] = "Order Management"
    elif any(x in lower for x in ["crm", "customer", "onboarding"]):
        meta["system"] = "CRM"
    elif any(x in lower for x in ["billing", "payment"]):
        meta["system"] = "Billing & Payments"
    elif "inventory" in lower or "wms" in lower:
        meta["system"] = "Inventory / WMS"
    return meta


async def rebuild_bm25(db: AsyncSession):
    global _bm25, _bm25_chunks
    result = await db.execute(select(DocumentChunk))
    chunks = [
        {
            "chunk_id": c.chunk_id,
            "document_id": c.document_id,
            "section_title": c.section_title,
            "content": c.content,
            "meta": dict(c.meta or {}),
        }
        for c in result.scalars().all()
    ]
    if not chunks:
        _bm25, _bm25_chunks = None, []
        return
    index = BM25([tokenize(c["content"]) for c in chunks])
    _bm25, _bm25_chunks = index, chunks
    logger.info("BM25 index rebuilt with %d chunks", len(chunks))


async def register_document(
    db: AsyncSession,
    filename: str,
    file_path: Path,
    title: Optional[str] = None,
    version: Optional[str] = None,
    system: Optional[str] = None,
    component: Optional[str] = None,
    status: Optional[str] = None,
    meta: Optional[dict] = None,
) -> Document:
    heuristics = extract_metadata_from_filename(filename)
    content = extract_text(file_path)

    file_size = file_path.stat().st_size if file_path.exists() else None
    checksum = None
    if file_path.exists():
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            for block in iter(lambda: f.read(65536), b""):
                h.update(block)
        checksum = h.hexdigest()

    doc = Document(
        doc_id=str(uuid.uuid4()),
        filename=filename,
        title=title or heuristics["title"],
        version=version or heuristics["version"],
        system=system or heuristics["system"],
        component=component or heuristics["component"],
        status=status,
        document_type="HLD",
        file_path=str(file_path),
        file_size=file_size,
        checksum=checksum,
        meta=meta or {},
        content_preview=(content or "")[:600] if content else None,
        full_text=content,
        indexed_at=datetime.utcnow(),
    )
    db.add(doc)
    await db.flush()

    chunk_count = 0
    if content:
        for i, (chunk_text, section_title) in enumerate(section_aware_chunk(content)):
            chunk = DocumentChunk(
                chunk_id=str(uuid.uuid4()),
                document_id=doc.id,
                chunk_index=i,
                section_title=section_title,
                content=chunk_text,
                content_length=len(chunk_text),
                meta={
                    "filename": filename,
                    "version": doc.version,
                    "system": doc.system,
                    "component": doc.component,
                    "title": doc.title,
                },
            )
            db.add(chunk)
            chunk_count += 1

    doc.chunk_count = chunk_count
    await db.commit()
    await db.refresh(doc)
    await rebuild_bm25(db)
    logger.info(f"Registered {filename} → {chunk_count} chunks")
    return doc


async def list_documents(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    system: Optional[str] = None,
    component: Optional[str] = None,
    search: Optional[str] = None,
) -> Tuple[List[Document], int]:
    q = select(Document)
    count_q = select(func.count(Document.id))

    if system:
        q = q.where(Document.system.ilike(f"%{system}%"))
        count_q = count_q.where(Document.system.ilike(f"%{system}%"))
    if component:
        q = q.where(Document.component.ilike(f"%{component}%"))
        count_q = count_q.where(Document.component.ilike(f"%{component}%"))
    if search:
        pattern = f"%{search}%"
        filt = or_(
            Document.filename.ilike(pattern),
            Document.title.ilike(pattern),
            Document.version.ilike(pattern),
            Document.content_preview.ilike(pattern),
        )
        q = q.where(filt)
        count_q = count_q.where(filt)

    total = (await db.execute(count_q)).scalar() or 0
    result = await db.execute(q.order_by(Document.updated_at.desc()).offset(skip).limit(limit))
    return list(result.scalars().all()), total


async def get_document_by_doc_id(db: AsyncSession, doc_id: str) -> Optional[Document]:
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    return result.scalar_one_or_none()


async def hybrid_search(
    db: AsyncSession,
    query: str,
    top_k: int = 8,
    system: Optional[str] = None,
    component: Optional[str] = None,
) -> List[dict]:
    """
    Local hybrid-style search using BM25 + optional metadata filters.
    Returns list of hit dicts ready for API / prompt augmentation.
    """
    if _bm25 is None or not _bm25_chunks:
        await rebuild_bm25(db)
    index, chunks = _bm25, _bm25_chunks
    if not index or not chunks:
        return []

    scores = index.get_scores(tokenize(query))
    ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)

    hits = []
    for idx, score in ranked:
        if score <= 0:
            break
        chunk = chunks[idx]
        meta = chunk["meta"]
        if system and system.lower() not in (meta.get("system") or "").lower():
            continue
        if component and component.lower() not in (meta.get("component") or "").lower():
            continue
        hits.append({
            "chunk_id": chunk["chunk_id"],
            "document_id": chunk["document_id"],
            "filename": meta.get("filename"),
            "title": meta.get("title"),
            "version": meta.get("version"),
            "system": meta.get("system"),
            "component": meta.get("component"),
            "section_title": chunk["section_title"],
            "score": float(score),
            "content_preview": chunk["content"][:400],
        })
        if len(hits) >= top_k:
            break
    return hits


async def get_stats(db: AsyncSession) -> dict:
    doc_count = (await db.execute(select(func.count(Document.id)))).scalar() or 0
    chunk_count = (await db.execute(select(func.count(DocumentChunk.id)))).scalar() or 0
    systems = (await db.execute(select(Document.system).where(Document.system.isnot(None)).distinct())).scalars().all()
    components = (await db.execute(select(Document.component).where(Document.component.isnot(None)).distinct())).scalars().all()
    versions = (await db.execute(select(Document.version).where(Document.version.isnot(None)).distinct())).scalars().all()
    return {
        "documents": doc_count,
        "chunks": chunk_count,
        "systems": sorted([s for s in systems if s]),
        "components": sorted([c for c in components if c]),
        "versions": sorted([v for v in versions if v]),
    }