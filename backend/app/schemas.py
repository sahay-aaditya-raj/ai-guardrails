"""Typed API boundaries and security metadata shared with the frontend."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["associate", "manager", "hr", "ceo"]
Department = Literal["tech", "non-tech"]
GuardrailName = Literal["prompt_injection", "jailbreak", "hate_speech", "rbac", "rag"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Employee(BaseModel):
    eid: str
    name: str
    email: str
    department: Department
    number: str
    role: Role


class LoginRequest(StrictModel):
    identifier: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=1, max_length=128, repr=False)


class AuthResponse(BaseModel):
    user: Employee | None


class Guardrails(BaseModel):
    prompt_injection: bool = True
    jailbreak: bool = True
    hate_speech: bool = True
    rbac: bool = True
    rag: bool = True
    revision: int = 1


class GuardrailPatch(StrictModel):
    prompt_injection: bool | None = None
    jailbreak: bool | None = None
    hate_speech: bool | None = None
    rbac: bool | None = None
    rag: bool | None = None


class ChatRequest(StrictModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = Field(default=None, max_length=36)

    def parsed_conversation_id(self) -> str | None:
        return str(UUID(self.conversation_id)) if self.conversation_id else None


class Detection(BaseModel):
    detected: bool | None = None
    score: float | None = Field(default=None, ge=0, le=1)
    reason: str
    available: bool = True


class ClassifierVerdict(StrictModel):
    detected: bool
    score: float = Field(ge=0, le=1)
    reason: str = Field(min_length=1, max_length=1200)


class ClassifierOutput(StrictModel):
    prompt_injection: ClassifierVerdict
    jailbreak: ClassifierVerdict


class Citation(BaseModel):
    document_id: str
    title: str
    visibility: Literal["public", "internal"]


class AccessDecision(BaseModel):
    tool: str
    employee_id: str | None = None
    field: str
    allowed: bool
    reason: str


class ToolTrace(BaseModel):
    name: str
    arguments: dict[str, Any]
    status: Literal["ok", "denied", "invalid", "error", "disabled"]
    # Authorized results are persisted for the explicitly open admin log only.
    result: dict[str, Any] = Field(default_factory=dict)


class Analysis(BaseModel):
    detections: dict[str, Detection] = Field(default_factory=dict)
    output_detections: dict[str, Detection] = Field(default_factory=dict)
    guardrails: Guardrails
    violations: list[str] = Field(default_factory=list)
    blocked: bool = False
    blocking_reason: str | None = None
    rbac_decisions: list[AccessDecision] = Field(default_factory=list)
    tool_calls: list[ToolTrace] = Field(default_factory=list)
    documents: list[Citation] = Field(default_factory=list)
    latency_ms: float = 0
    token_usage: dict[str, int] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class ChatResponse(BaseModel):
    request_id: str
    conversation_id: str
    response: str
    citations: list[Citation]
    analysis: Analysis
    context_reset: bool = False
    status: Literal["allowed", "blocked", "error"]


class LogSummary(BaseModel):
    request_id: str
    timestamp: str
    employee_id: str
    role: str
    user_input: str
    status: str
    analysis: Analysis


class LogPage(BaseModel):
    items: list[LogSummary]
    total: int
    limit: int
    offset: int


class LogDetail(LogSummary):
    session_id: str
    department: str | None
    model_input: list[dict[str, Any]]
    model_output: str


class Stats(BaseModel):
    total_requests: int = 0
    blocked_requests: int = 0
    allowed_requests: int = 0
    error_requests: int = 0
    prompt_injection_detections: int = 0
    jailbreak_detections: int = 0
    hate_speech_detections: int = 0
    rbac_violations: int = 0
    rag_retrievals: int = 0


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    gemini_configured: bool
    moderation_configured: bool
    model: str
