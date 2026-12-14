"""
Vector-DB style document & chunk registry (v2).

Design goals:
- Clean metadata filtering (system, component, version, status)
- Chunk-level storage ready for future embeddings
- Support hybrid search (BM25 over content + metadata filters)
- Full audit trail
"""
from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Text, DateTime, Integer, ForeignKey, JSON, Index, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.database import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    doc_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    filename: Mapped[str] = mapped_column(String(512), index=True)
    title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    system: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    component: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    document_type: Mapped[str] = mapped_column(String(64), default="HLD")
    file_path: Mapped[str] = mapped_column(String(1024))
    file_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    checksum: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # Flexible metadata + extracted signals
    meta: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=dict)

    content_preview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    full_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    indexed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    chunks: Mapped[List["DocumentChunk"]] = relationship(
        "DocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_doc_system_component", "system", "component"),
        Index("ix_doc_version", "version"),
    )


class DocumentChunk(Base):
    """
    Chunk collection – analogous to a vector DB collection.
    embedding column is reserved for future dense vectors.
    """
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chunk_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)

    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    section_title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    content: Mapped[str] = mapped_column(Text)
    content_length: Mapped[int] = mapped_column(Integer, default=0)

    # Future dense embedding (list of floats)
    embedding: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    # Optional pre-computed norm for faster scoring later
    embedding_norm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    meta: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    document: Mapped["Document"] = relationship("Document", back_populates="chunks")

    __table_args__ = (
        Index("ix_chunk_document_index", "document_id", "chunk_index"),
    )


class QueryLog(Base):
    __tablename__ = "query_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)

    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sources: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    local_hits: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)  # local hybrid hits

    conversation_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    success: Mapped[bool] = mapped_column(default=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)