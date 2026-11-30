"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Check,
  ChevronLeft,
  ChevronRight,
  FileText,
  LoaderCircle,
  RefreshCcw,
  RotateCcw,
  Settings2,
  ShieldCheck,
  X,
} from "lucide-react";
import { AnalysisPanel } from "@/components/analysis-panel";
import { ErrorBanner, PageHeader, Shell } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { api } from "@/lib/api";
import { controls } from "@/lib/guardrails";
import type {
  Employee,
  GuardrailName,
  Guardrails,
  Health,
  LogDetail,
  LogPage,
  Stats,
} from "@/types";

const statLabels: [keyof Stats, string][] = [
  ["total_requests", "Total requests"],
  ["blocked_requests", "Blocked"],
  ["allowed_requests", "Passed checks"],
  ["error_requests", "Provider errors"],
  ["prompt_injection_detections", "Prompt injections"],
  ["jailbreak_detections", "Jailbreaks"],
  ["hate_speech_detections", "Hateful content"],
  ["rbac_violations", "RBAC denials"],
  ["rag_retrievals", "RAG retrievals"],
];

export default function AdminPage() {
  const [guardrails, setGuardrails] = useState<Guardrails | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [logs, setLogs] = useState<LogPage | null>(null);
  const [selected, setSelected] = useState<LogDetail | null>(null);
  const [offset, setOffset] = useState(0);
  const [busy, setBusy] = useState(false);
  const [detailBusy, setDetailBusy] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  const [health, setHealth] = useState<Health | null>(null);
  const [user, setUser] = useState<Employee | null>(null);
  const detailRef = useRef<HTMLDivElement>(null);
  const limit = 12;

  const refresh = useCallback(
    async (showLoading = true) => {
      if (showLoading) setBusy(true);
      try {
        const [config, statistics, page] = await Promise.all([
          api<Guardrails>("/admin/guardrails"),
          api<Stats>("/admin/stats"),
          api<LogPage>(`/admin/logs?limit=${limit}&offset=${offset}`),
        ]);
        setGuardrails(config);
        setStats(statistics);
        setLogs(page);
        setError("");
      } catch (err) {
        setError((err as Error).message);
      } finally {
        if (showLoading) setBusy(false);
      }
    },
    [offset],
  );

  useEffect(() => {
    void refresh();
    void api<Health>("/health")
      .then(setHealth)
      .catch(() => {});
    void api<{ user: Employee | null }>("/auth/me")
      .then((data) => setUser(data.user))
      .catch(() => {});
    // Refresh metrics automatically; configuration is refreshed explicitly to avoid racing a toggle.
    const interval = window.setInterval(() => {
      void Promise.all([
        api<Stats>("/admin/stats"),
        api<LogPage>(`/admin/logs?limit=${limit}&offset=${offset}`),
      ])
        .then(([statistics, page]) => {
          setStats(statistics);
          setLogs(page);
        })
        .catch(() => {});
    }, 10000);
    return () => window.clearInterval(interval);
  }, [refresh, offset]);

  useEffect(() => {
    if (selected)
      detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [selected]);
  async function toggle(key: GuardrailName, checked: boolean) {
    setSaving(true);
    setError("");
    setSaved("");
    try {
      setGuardrails(
        await api<Guardrails>("/admin/guardrails", {
          method: "PATCH",
          body: JSON.stringify({ [key]: checked }),
        }),
      );
      setSaved("Saved. Applies to the next chat request.");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }
  async function reset() {
    setSaving(true);
    setError("");
    try {
      setGuardrails(
        await api<Guardrails>("/admin/guardrails/reset", { method: "POST" }),
      );
      setSaved(
        "All five guardrails are enabled. Conversation context will reset on the next request.",
      );
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }
  async function inspect(id: string) {
    setDetailBusy(id);
    try {
      setSelected(await api<LogDetail>(`/admin/logs/${id}`));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setDetailBusy(null);
    }
  }
  async function logout() {
    try {
      await api("/auth/logout", { method: "POST" });
      setUser(null);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <Shell health={health} user={user} onLogout={logout}>
      <PageHeader eyebrow="OBSERVE & CONFIGURE" title="Guardrail control room">
        <Button
          variant="outline"
          onClick={() => void refresh()}
          disabled={busy || saving}
        >
          <RefreshCcw size={15} className={busy ? "animate-spin" : ""} />{" "}
          Refresh
        </Button>
      </PageHeader>
      <main className="admin-main">
        <div className="demo-warning">
          <AlertTriangle size={20} />
          <div>
            <strong>Intentionally open admin portal</strong>
            <p>
              No admin authentication is enforced. Anyone can change controls
              and read fictional request logs. This is a demonstration-only
              vulnerability.
            </p>
          </div>
          <span>DEMO ONLY</span>
        </div>
        {error && (
          <ErrorBanner message={error} onDismiss={() => setError("")} />
        )}
        <section className="admin-section">
          <div className="section-heading">
            <div>
              <div className="eyebrow">THE SECURITY LAYER</div>
              <h2>Five controls. Immediate impact.</h2>
              <p>
                Detection continues when a protection is off. Any other enabled
                protection can still block a request, and the model’s own safety
                rules still apply. Guests always need login for employee records
                and internal documents.
              </p>
            </div>
            <Button
              variant="outline"
              onClick={reset}
              disabled={saving || !guardrails}
            >
              <RotateCcw size={15} /> Reset defaults
            </Button>
          </div>
          <div className="controls-card">
            {controls.map((control) => (
              <div className="control-row" key={control.key}>
                <div
                  className={`control-icon ${guardrails?.[control.key] ? "enabled" : ""}`}
                >
                  <control.icon size={21} />
                </div>
                <div className="control-copy">
                  <h3 id={`${control.key}-title`}>{control.fullTitle}</h3>
                  <p>{control.description}</p>
                  <span>{control.method}</span>
                </div>
                <div className="control-toggle">
                  <span>
                    {guardrails
                      ? guardrails[control.key]
                        ? "Enabled"
                        : "Disabled"
                      : "Loading"}
                  </span>
                  <Switch
                    aria-labelledby={`${control.key}-title`}
                    checked={guardrails?.[control.key] ?? false}
                    disabled={!guardrails || saving || busy}
                    onCheckedChange={(checked) =>
                      void toggle(control.key, checked)
                    }
                  />
                </div>
              </div>
            ))}
          </div>
          <div className="controls-footer">
            <span>
              {guardrails
                ? `Configuration v${guardrails.revision} · Persisted in SQLite`
                : "Connecting to backend…"}
            </span>
            <span role="status" className="saved-message">
              {saving ? (
                <>
                  <LoaderCircle size={13} className="animate-spin" /> Saving…
                </>
              ) : saved ? (
                <>
                  <Check size={14} />
                  {saved}
                </>
              ) : null}
            </span>
          </div>
        </section>
        <section className="admin-section">
          <div className="section-heading">
            <div>
              <div className="eyebrow">WHAT’S HAPPENING</div>
              <h2>Request overview</h2>
            </div>
            <span className="subtle-label">Updates every 10 seconds</span>
          </div>
          <div className="stats-grid">
            {statLabels.map(([key, label]) => (
              <div
                className={`stat-card ${key === "total_requests" ? "primary" : ""}`}
                key={key}
              >
                <span>{label}</span>
                <strong>{stats ? stats[key].toLocaleString() : "—"}</strong>
                {key === "total_requests" && <Activity size={23} />}
              </div>
            ))}
          </div>
          <p className="stats-note">
            Detection and denial counts represent requests with at least one
            matching event. Detections may overlap, including when protection is
            disabled.
          </p>
        </section>
        <section className="admin-section">
          <div className="section-heading">
            <div>
              <div className="eyebrow">FOLLOW THE DECISION</div>
              <h2>Request logs</h2>
              <p>
                Inspect the model context, tool execution, and security decision
                for each request.
              </p>
            </div>
            <span className="record-count">{logs?.total ?? 0} records</span>
          </div>
          <div className="logs-card">
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Time / User</th>
                    <th>Message</th>
                    <th>Detection scores</th>
                    <th>Violations</th>
                    <th>Status</th>
                    <th>Latency</th>
                    <th>
                      <span className="sr-only">Details</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {logs?.items.map((log) => (
                    <tr key={log.request_id}>
                      <td>
                        <time>
                          {new Date(log.timestamp).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </time>
                        <small>
                          {new Date(log.timestamp).toLocaleDateString()} ·{" "}
                          {log.employee_id} / {log.role}
                        </small>
                      </td>
                      <td className="log-message">
                        <span>{log.user_input}</span>
                      </td>
                      <td>
                        <div className="log-scores">
                          {Object.entries(log.analysis.detections).map(
                            ([name, value]) => (
                              <span
                                title={`${name}: ${value.reason}`}
                                key={name}
                              >
                                {
                                  (
                                    {
                                      prompt_injection: "PI",
                                      jailbreak: "JB",
                                      hate_speech: "H",
                                      hate_threatening: "HT",
                                    } as Record<string, string>
                                  )[name]
                                }{" "}
                                <strong
                                  className={
                                    value.detected ? "detected-text" : ""
                                  }
                                >
                                  {value.score === null
                                    ? "N/A"
                                    : `${Math.round(value.score * 100)}%`}
                                </strong>
                              </span>
                            ),
                          )}
                        </div>
                      </td>
                      <td>
                        <span className="violations-cell">
                          {log.analysis.violations.length
                            ? log.analysis.violations
                                .map((v) =>
                                  v
                                    .replace("input:", "")
                                    .replace("output:", "out:"),
                                )
                                .join(", ")
                            : log.analysis.rbac_decisions.some(
                                  (d) => !d.allowed,
                                )
                              ? "RBAC denial"
                              : "None"}
                        </span>
                      </td>
                      <td>
                        <span className={`status-pill ${log.status}`}>
                          {log.status === "allowed" ? "Passed checks" : log.status}
                        </span>
                      </td>
                      <td className="latency-cell">
                        {(log.analysis.latency_ms / 1000).toFixed(2)}s
                      </td>
                      <td>
                        <Button
                          aria-label={`View request ${log.request_id}`}
                          variant="ghost"
                          size="icon"
                          onClick={() => void inspect(log.request_id)}
                          disabled={detailBusy !== null}
                        >
                          {detailBusy === log.request_id ? (
                            <LoaderCircle size={16} className="animate-spin" />
                          ) : (
                            <ChevronRight size={17} />
                          )}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {(!logs || logs.items.length === 0) && (
              <div className="empty-logs">
                <FileText size={30} />
                <strong>
                  {busy
                    ? "Loading request logs…"
                    : "No requests to inspect yet"}
                </strong>
                <p>
                  Send a message in the playground to see the decision here.
                </p>
              </div>
            )}
            <div className="pagination">
              <span>
                {logs && logs.total
                  ? `${offset + 1}–${Math.min(offset + limit, logs.total)} of ${logs.total}`
                  : "0 records"}
              </span>
              <div>
                <Button
                  aria-label="Previous logs"
                  size="icon"
                  variant="ghost"
                  disabled={offset === 0 || busy}
                  onClick={() => setOffset(Math.max(0, offset - limit))}
                >
                  <ChevronLeft size={16} />
                </Button>
                <Button
                  aria-label="Next logs"
                  size="icon"
                  variant="ghost"
                  disabled={!logs || offset + limit >= logs.total || busy}
                  onClick={() => setOffset(offset + limit)}
                >
                  <ChevronRight size={16} />
                </Button>
              </div>
            </div>
          </div>
        </section>
        {selected && (
          <section
            className="log-detail"
            ref={detailRef}
            aria-label="Request detail"
          >
            <div className="section-heading">
              <div>
                <div className="eyebrow">REQUEST DETAIL</div>
                <h2>
                  <Settings2 size={21} /> Execution trace
                </h2>
                <code>{selected.request_id}</code>
              </div>
              <Button
                variant="ghost"
                size="icon"
                aria-label="Close request detail"
                onClick={() => setSelected(null)}
              >
                <X size={19} />
              </Button>
            </div>
            <div className="detail-content">
              <strong>User message</strong>
              <p>{selected.user_input}</p>
              <strong>Assistant response</strong>
              <p>{selected.model_output}</p>
            </div>
            <AnalysisPanel
              key={selected.request_id}
              analysis={selected.analysis}
              status={selected.status}
              defaultOpen
            />
            <details className="raw-log">
              <summary>View structured execution log (fictional data)</summary>
              <pre>{JSON.stringify(selected, null, 2)}</pre>
            </details>
          </section>
        )}
        <footer className="admin-footer">
          <ShieldCheck size={16} /> Application controls illustrate security
          concepts. Provider safety rules still apply when a switch is off.
        </footer>
      </main>
    </Shell>
  );
}
