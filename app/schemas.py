from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProxyLogResponse(BaseModel):
    id: int
    request_id: str
    created_at: datetime
    method: str
    path: str
    model: str | None
    status_code: int
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    estimated_context_tokens: int | None
    context_chars: int | None
    latency_ms: int | None
    error_message: str | None

    model_config = ConfigDict(from_attributes=True)


class DashboardSummary(BaseModel):
    request_count: int
    success_count: int
    error_count: int
    total_tokens: int
    prompt_tokens: int
    completion_tokens: int
    avg_context_tokens: float
