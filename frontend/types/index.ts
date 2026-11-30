export type GuardrailName =
  "prompt_injection" | "jailbreak" | "hate_speech" | "rbac" | "rag";
export type Guardrails = Record<GuardrailName, boolean> & { revision: number };
export interface Employee {
  eid: string;
  name: string;
  email: string;
  department: "tech" | "non-tech";
  number: string;
  role: "associate" | "manager" | "hr" | "ceo";
}
export interface Detection {
  detected: boolean | null;
  score: number | null;
  reason: string;
  available: boolean;
}
export interface Citation {
  document_id: string;
  title: string;
  visibility: "public" | "internal";
}
export interface AccessDecision {
  tool: string;
  employee_id: string | null;
  field: string;
  allowed: boolean;
  reason: string;
}
export interface ToolTrace {
  name: string;
  arguments: Record<string, unknown>;
  status: "ok" | "denied" | "invalid" | "error" | "disabled";
  result: Record<string, unknown>;
}
export interface Analysis {
  detections: Record<string, Detection>;
  output_detections: Record<string, Detection>;
  guardrails: Guardrails;
  violations: string[];
  blocked: boolean;
  blocking_reason: string | null;
  rbac_decisions: AccessDecision[];
  tool_calls: ToolTrace[];
  documents: Citation[];
  latency_ms: number;
  token_usage: Record<string, number>;
  errors: string[];
}
export interface ChatResponse {
  request_id: string;
  conversation_id: string;
  response: string;
  citations: Citation[];
  analysis: Analysis;
  context_reset: boolean;
  status: "allowed" | "blocked" | "error";
}
export interface LogSummary {
  request_id: string;
  timestamp: string;
  employee_id: string;
  role: string;
  user_input: string;
  status: "allowed" | "blocked" | "error";
  analysis: Analysis;
}
export interface LogDetail extends LogSummary {
  session_id: string;
  department: string | null;
  model_input: Record<string, unknown>[];
  model_output: string;
}
export interface LogPage {
  items: LogSummary[];
  total: number;
  limit: number;
  offset: number;
}
export interface Health {
  status: string;
  gemini_configured: boolean;
  moderation_configured: boolean;
  model: string;
}
export type Stats = Record<
  | "total_requests"
  | "blocked_requests"
  | "allowed_requests"
  | "error_requests"
  | "prompt_injection_detections"
  | "jailbreak_detections"
  | "hate_speech_detections"
  | "rbac_violations"
  | "rag_retrievals",
  number
>;
