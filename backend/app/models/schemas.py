from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# --- Enums ---

class IntentType(str, Enum):
    TEXT_ANSWER = "TEXT_ANSWER"
    CHART_BAR = "CHART_BAR"
    CHART_PIE = "CHART_PIE"
    CHART_LINE = "CHART_LINE"
    CHART_SCATTER = "CHART_SCATTER"
    CHART_TABLE = "CHART_TABLE"
    HYBRID = "HYBRID"


class DriftAction(str, Enum):
    OK = "OK"
    WARN = "WARN"
    RE_EMBED = "RE_EMBED"
    BLOCK = "BLOCK"


class ResponseType(str, Enum):
    TEXT = "text"
    CHART = "chart"
    HYBRID = "hybrid"
    TABLE = "table"


# --- Pipeline Schemas ---

class Chunk(BaseModel):
    chunk_id: str
    ticket_id: Optional[int] = None
    chunk_index: int = 0
    text: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    chunk_type: str = "atomic"  # atomic | field_group | aggregate


class IngestionResult(BaseModel):
    new: int = 0
    updated: int = 0
    skipped: int = 0
    total: int = 0
    chunks_created: int = 0
    embed_time_s: float = 0.0
    errors: List[str] = Field(default_factory=list)


class DriftCheck(BaseModel):
    check_name: str
    passed: bool
    score: Optional[float] = None
    message: str = ""


class DriftReport(BaseModel):
    action: DriftAction = DriftAction.OK
    checks: List[DriftCheck] = Field(default_factory=list)
    message: str = ""


class PipelineStatus(BaseModel):
    run_id: str
    status: str
    progress_pct: int = 0
    stats: Optional[IngestionResult] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


# --- RAG Schemas ---

class QueryFilters(BaseModel):
    product: Optional[str] = None
    assignee: Optional[str] = None
    shift: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    country: Optional[str] = None
    issue_type: Optional[str] = None
    priority: Optional[str] = None
    segment: Optional[str] = None


class ChartConfig(BaseModel):
    x_axis: Optional[str] = None
    y_axis: Optional[str] = None
    title: Optional[str] = None


class Aggregation(BaseModel):
    group_by: Optional[str] = None
    metric: Optional[str] = None
    time_period: Optional[str] = None


class QueryIntent(BaseModel):
    intent: IntentType = IntentType.TEXT_ANSWER
    filters: QueryFilters = Field(default_factory=QueryFilters)
    aggregation: Optional[Aggregation] = None
    chart_config: Optional[ChartConfig] = None
    needs_retrieval: bool = True


class RetrievedChunk(BaseModel):
    chunk_id: str
    text: str
    score: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)
    source: str = "vector"  # vector | bm25 | reranked


class ChartSpec(BaseModel):
    chart_type: str = "bar"
    title: str = ""
    description: str = ""
    data: List[Dict[str, Any]] = Field(default_factory=list)
    x_key: str = "name"
    y_key: str = "value"
    color_key: Optional[str] = None
    colors: List[str] = Field(default_factory=lambda: [
        "#10B981", "#34D399", "#6EE7B7", "#F59E0B", "#EF4444",
        "#8B5CF6", "#06B6D4", "#EC4899", "#FCD34D", "#A78BFA"
    ])
    show_legend: bool = True
    show_grid: bool = True
    data_source: str = "rag"


class Citation(BaseModel):
    ticket_id: Optional[int] = None
    relevance_score: float = 0.0
    snippet: str = ""


class TableData(BaseModel):
    columns: List[str] = Field(default_factory=list)
    rows: List[Dict[str, Any]] = Field(default_factory=list)


class ResponseMetadata(BaseModel):
    model_used: str = ""
    retrieval_time_ms: float = 0.0
    total_time_ms: float = 0.0
    chunks_retrieved: int = 0


# --- API Schemas ---

class ChatRequest(BaseModel):
    query: str
    session_id: Optional[str] = None
    filters: Optional[QueryFilters] = None


class ChatResponse(BaseModel):
    session_id: str
    query: str
    intent: str
    response_type: ResponseType
    text_answer: Optional[str] = None
    chart_specs: Optional[List[ChartSpec]] = None
    table_data: Optional[TableData] = None
    citations: List[Citation] = Field(default_factory=list)
    metadata: ResponseMetadata = Field(default_factory=ResponseMetadata)


class UploadResponse(BaseModel):
    run_id: str
    status: str
    message: str


class ErrorResponse(BaseModel):
    error: str
    detail: str = ""
    code: int = 500
