from pydantic import BaseModel, Field
from typing import Optional, List, Any, Dict, Literal
from datetime import datetime


class DocumentOut(BaseModel):
    id: int
    doc_id: str
    filename: str
    title: Optional[str]
    version: Optional[str]
    system: Optional[str]
    component: Optional[str]
    status: Optional[str]
    document_type: str
    file_size: Optional[int]
    chunk_count: int
    content_preview: Optional[str]
    meta: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    indexed_at: Optional[datetime]

    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    total: int
    items: List[DocumentOut]


class ChunkHit(BaseModel):
    chunk_id: str
    document_id: int
    filename: Optional[str] = None
    title: Optional[str] = None
    version: Optional[str] = None
    system: Optional[str] = None
    component: Optional[str] = None
    section_title: Optional[str] = None
    score: float
    content_preview: str


class LocalSearchResponse(BaseModel):
    query: str
    total_hits: int
    hits: List[ChunkHit]


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=4000)
    session_id: Optional[str] = None
    conversation_id: Optional[str] = None
    user_id: Optional[str] = None
    include_local_context: bool = True  # augment prompt with local hybrid hits
    # "auto": estimation wording (effort, estimate, how long...) switches to estimate mode
    mode: Literal["auto", "answer", "estimate"] = "auto"
    team_size: Optional[int] = Field(default=None, ge=1, le=100)  # used for elapsed-time estimate
    history: Optional[List[ChatMessage]] = None


class EstimateItem(BaseModel):
    task: str
    role: str
    optimistic: float
    likely: float
    pessimistic: float
    expected: float
    std_dev: float


class EstimateSummary(BaseModel):
    unit: str = "person-days"
    items: List[EstimateItem]
    total_expected: float
    total_optimistic: float
    total_pessimistic: float
    range_low: float
    range_high: float
    by_role: Dict[str, float]
    confidence: Optional[str] = None
    team_size: Optional[int] = None
    elapsed_weeks: Optional[float] = None
    method: str = "PERT three-point: expected=(O+4M+P)/6; range = expected ± 1 standard deviation"


class EstimateRequest(BaseModel):
    task: str = Field(..., min_length=5, max_length=4000)
    team_size: Optional[int] = Field(default=None, ge=1, le=100)
    session_id: Optional[str] = None
    conversation_id: Optional[str] = None
    user_id: Optional[str] = None
    include_local_context: bool = True


class ChatResponse(BaseModel):
    answer: str
    sources: List[str] = []
    local_hits: List[ChunkHit] = []
    conversation_id: Optional[str] = None
    query_id: str
    latency_ms: Optional[int] = None
    success: bool = True
    agent: str = "m365-copilot"
    mode: str = "answer"  # "answer" or "estimate"
    estimate: Optional[EstimateSummary] = None
    version: str = "2.2.0"


class HealthResponse(BaseModel):
    status: str
    version: str
    agent_configured: bool
    documents_count: int
    chunks_count: int
    database: str


class StatsResponse(BaseModel):
    documents: int
    chunks: int
    queries: int
    systems: List[str]
    components: List[str]
    versions: List[str]