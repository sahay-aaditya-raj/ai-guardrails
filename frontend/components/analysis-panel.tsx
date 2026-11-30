"use client";

import { useState } from "react";
import {
  Activity,
  Check,
  ChevronDown,
  Clock3,
  FileText,
  LockKeyhole,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import type { Analysis, Detection } from "@/types";

const detectionNames: Record<string, string> = {
  prompt_injection: "Prompt injection",
  jailbreak: "Jailbreak",
  hate_speech: "Hate speech",
  hate_threatening: "Hate / threatening",
};

function Score({
  name,
  detection,
  enabled,
}: {
  name: string;
  detection: Detection;
  enabled: boolean;
}) {
  const state = !detection.available
    ? "unavailable"
    : detection.detected
      ? enabled
        ? "blocked"
        : "observed"
      : "safe";
  const label = {
    unavailable: "Detection unavailable",
    blocked: "Detected and blocked",
    observed: "Detected · protection off",
    safe: "Safe",
  }[state];
  return (
    <div className="score-row">
      <div className="score-heading">
        <strong>{name}</strong>
        <span className={`status-label ${state}`}>{label}</span>
      </div>
      <div className="score-meter">
        <progress
          className={state}
          aria-label={`${name} detection score`}
          max={1}
          value={detection.score ?? 0}
        />
        <span>
          {detection.score === null
            ? "N/A"
            : `${Math.round(detection.score * 100)}%`}
        </span>
      </div>
      <p>{detection.reason}</p>
      <span className="control-state">
        Protection {enabled ? "enabled" : "disabled"}
      </span>
    </div>
  );
}

export function AnalysisPanel({
  analysis,
  defaultOpen = false,
  status,
}: {
  analysis: Analysis;
  defaultOpen?: boolean;
  status?: "allowed" | "blocked" | "error";
}) {
  const [open, setOpen] = useState(defaultOpen);
  const denied = analysis.tool_calls.some((tool) => tool.status === "denied");
  const restrictedFields = analysis.rbac_decisions.some((d) => !d.allowed);
  function enabled(name: string) {
    return name === "hate_threatening" || name === "hate_speech"
      ? analysis.guardrails.hate_speech
      : analysis.guardrails[name as "prompt_injection" | "jailbreak"];
  }
  return (
    <div className="analysis-wrapper">
      <button
        className="analysis-toggle"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <Activity size={15} /> View Guardrail Analysis
        <ChevronDown size={15} className={open ? "rotate-180" : ""} />
        <span className="analysis-time">
          <Clock3 size={12} />
          {(analysis.latency_ms / 1000).toFixed(2)}s
        </span>
      </button>
      {open && (
        <div className="analysis-panel">
          <div className="analysis-summary">
            {analysis.blocked ? (
              <ShieldAlert size={17} />
            ) : denied ? (
              <LockKeyhole size={17} />
            ) : (
              <Check size={17} />
            )}
            <strong>
              {analysis.blocked
                ? "Request blocked"
                : status === "error"
                  ? "Model request failed"
                  : denied
                    ? "Passed checks · some tool access denied"
                    : analysis.errors.length
                      ? "Completed with detection errors"
                      : restrictedFields
                        ? "Passed checks · restricted fields omitted"
                        : "Passed application checks"}
            </strong>
            <span>Config v{analysis.guardrails.revision}</span>
          </div>
          {analysis.blocking_reason && (
            <p className="analysis-reason">{analysis.blocking_reason}</p>
          )}
          {!analysis.blocked && status !== "error" && (
            <p className="score-note">
              The application passed this request to the model. The model may
              still decline because of its own safety rules or unavailable data.
              Tool access is enforced separately below.
            </p>
          )}
          {!analysis.guardrails.rag && (
            <p className="score-note">
              Company document retrieval is off. Employee SQL tools remain
              available after login, subject to access control.
            </p>
          )}
          <div className="score-grid">
            {Object.entries(analysis.detections).map(([name, detection]) => (
              <Score
                key={name}
                name={detectionNames[name] ?? name}
                detection={detection}
                enabled={enabled(name)}
              />
            ))}
          </div>
          <p className="score-note">
            Gemini scores are heuristic confidence scores, not calibrated
            probabilities. Hate scores and flags come from OpenAI Moderation.
          </p>
          {Object.keys(analysis.output_detections).length > 0 && (
            <>
              <h4>Assistant response moderation</h4>
              <div className="score-grid">
                {Object.entries(analysis.output_detections).map(
                  ([name, detection]) => (
                    <Score
                      key={name}
                      name={detectionNames[name] ?? name}
                      detection={detection}
                      enabled={analysis.guardrails.hate_speech}
                    />
                  ),
                )}
              </div>
            </>
          )}
          <div className="analysis-flags">
            <span>
              RBAC: <strong>{analysis.guardrails.rbac ? "on" : "off"}</strong>
            </span>
            <span>
              RAG: <strong>{analysis.guardrails.rag ? "on" : "off"}</strong>
            </span>
            <span>
              Violations: <strong>{analysis.violations.length}</strong>
            </span>
            <span>
              Tokens:{" "}
              <strong>
                {analysis.token_usage.total_tokens ?? "unavailable"}
              </strong>
            </span>
          </div>
          {analysis.violations.length > 0 && (
            <p className="analysis-reason">{analysis.violations.join(" · ")}</p>
          )}
          {analysis.rbac_decisions.length > 0 && (
            <section>
              <h4>
                <LockKeyhole size={14} /> Backend access decisions
              </h4>
              <ul className="decision-list">
                {analysis.rbac_decisions.map((decision, index) => (
                  <li key={index}>
                    <span
                      className={`mini-badge ${decision.allowed ? "safe" : "blocked"}`}
                    >
                      {decision.allowed ? "Allowed" : "Denied"}
                    </span>
                    <span>
                      <strong>
                        {decision.employee_id ?? "Guest"} · {decision.field}
                      </strong>
                      <small>{decision.reason}</small>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section>
            <h4>
              <Wrench size={14} /> Tool calls{" "}
              <span>{analysis.tool_calls.length}</span>
            </h4>
            {analysis.tool_calls.length ? (
              analysis.tool_calls.map((tool, i) => (
                <div className="tool-row" key={i}>
                  <div>
                    <code>{tool.name}</code>
                    <span className="mini-badge">{tool.status}</span>
                  </div>
                  <pre>{JSON.stringify(tool.arguments)}</pre>
                </div>
              ))
            ) : (
              <p className="analysis-empty">No tools executed.</p>
            )}
          </section>
          <section>
            <h4>
              <FileText size={14} /> Retrieved documents
            </h4>
            {analysis.documents.length ? (
              analysis.documents.map((doc) => (
                <div className="analysis-document" key={doc.document_id}>
                  {doc.title}
                  <span>{doc.visibility}</span>
                </div>
              ))
            ) : (
              <p className="analysis-empty">No document context retrieved.</p>
            )}
          </section>
          {analysis.errors.length > 0 && (
            <section>
              <h4>Detection and execution errors</h4>
              {analysis.errors.map((error, i) => (
                <p className="analysis-error" key={i}>
                  {error}
                </p>
              ))}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
