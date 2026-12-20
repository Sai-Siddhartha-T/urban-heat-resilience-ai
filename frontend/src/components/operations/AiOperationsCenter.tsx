import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "../../services/apiClient";

interface JobRecord {
  id: string;
  kind: string;
  status: string;
  progress: number;
  inputs?: { city?: string };
  error?: string | null;
  created_at: string;
  updated_at: string;
}

interface ApprovalRecord {
  id: string;
  workflow_id: string;
  city: string;
  status: "pending" | "approved" | "changes_requested" | "rejected";
  summary: string;
  reviewer?: string | null;
  decision_note?: string | null;
  created_at: string;
  decided_at?: string | null;
}

interface ModuleStatus {
  module: string;
  models: string[];
  status: string;
}

interface AskResponse {
  answer: string;
  sources: { id: string; title: string; snippet: string }[];
}

type TabKey = "review" | "activity" | "decisions";

function friendlyJobTitle(kind: string): string {
  const k = kind.toLowerCase();
  if (k.includes("landsat") || k.includes("satellite")) return "Updating satellite heat data";
  if (k.includes("heat") || k.includes("thermal")) return "Checking temperature patterns";
  if (k.includes("risk")) return "Checking high-risk areas";
  if (k.includes("sim") || k.includes("mitigation")) return "Testing cooling options";
  if (k.includes("opt")) return "Finding best cooling locations";
  if (k.includes("report")) return "Preparing report";
  return "Running heat analysis";
}

function friendlySummary(summary: string): string {
  return summary
    .replace(/\(municipal_outline\)/gi, "using the city boundary")
    .replace(/\(municipal_wards\)/gi, "using ward-level data")
    .replace(/Heatwise action plan/gi, "Cooling action plan");
}

function friendlyStatus(status: string): string {
  if (status === "pending") return "Waiting for review";
  if (status === "approved") return "Approved";
  if (status === "changes_requested") return "Changes requested";
  if (status === "rejected") return "Declined";
  if (status === "queued" || status === "running") return "In progress";
  if (status === "completed" || status === "done") return "Done";
  if (status === "failed" || status === "error") return "Issue found";
  return status;
}

function formatDate(iso?: string | null): string {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso.slice(0, 16);
  }
}

const glassPanel: React.CSSProperties = {
  background: "rgba(6, 16, 36, 0.82)",
  backdropFilter: "blur(14px)",
  WebkitBackdropFilter: "blur(14px)",
  border: "1px solid rgba(147, 197, 253, 0.24)",
  borderRadius: 14,
  padding: "18px 20px",
  boxShadow: "0 10px 30px rgba(0, 0, 0, 0.35)",
};

export const AiOperationsCenter: React.FC<{ city: string }> = ({ city }) => {
  const qc = useQueryClient();
  const [question, setQuestion] = useState("");
  const [activeTab, setActiveTab] = useState<TabKey>("review");
  const [scope, setScope] = useState<"city" | "all">("city");
  const [feedback, setFeedback] = useState<{ text: string; tone: "info" | "ok" | "err" } | null>(null);

  const health = useQuery({
    queryKey: ["ops-health"],
    queryFn: () => request<{ status: string }>("/health"),
    refetchInterval: 30_000,
  });

  const jobs = useQuery({
    queryKey: ["ops-jobs"],
    queryFn: () => request<{ jobs: JobRecord[] }>("/jobs?limit=30"),
    refetchInterval: 15_000,
  });

  const approvals = useQuery({
    queryKey: ["ops-approvals"],
    queryFn: () => request<{ approvals: ApprovalRecord[] }>("/approvals?limit=30"),
    refetchInterval: 15_000,
  });

  const registry = useQuery({
    queryKey: ["ops-registry"],
    queryFn: () => request<{ modules: ModuleStatus[] }>("/models/registry"),
    staleTime: 60_000,
  });

  const ask = useMutation({
    mutationFn: (q: string) => request<AskResponse>("/india/city/ask", { city, question: q }),
  });

  const createPlan = useMutation({
    mutationFn: () => request("/agents/run", { city, intent: "full_plan" }),
    onSuccess: () => {
      setActiveTab("review");
      setScope("city");
      setFeedback({ text: `New cooling plan for ${city} is ready for your review below.`, tone: "ok" });
      void qc.invalidateQueries({ queryKey: ["ops-approvals"] });
    },
    onError: () => {
      setFeedback({ text: "Could not create the cooling plan right now. Please try again.", tone: "err" });
    },
  });

  const decide = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "approved" | "changes_requested" | "rejected" }) =>
      request(`/approvals/${id}/decide`, {
        decision,
        reviewer: "City Reviewer",
        decision_note:
          decision === "approved"
            ? "Approved from AI Operations Center."
            : decision === "changes_requested"
              ? "Requested updates before finalizing."
              : "Declined during review.",
      }),
    onSuccess: (_data, vars) => {
      setFeedback({ text: `Saved: ${friendlyStatus(vars.decision)}.`, tone: "ok" });
      void qc.invalidateQueries({ queryKey: ["ops-approvals"] });
    },
    onError: () => {
      setFeedback({ text: "Could not save your decision. Please try again.", tone: "err" });
    },
  });

  const allJobs = jobs.data?.jobs ?? [];
  const allApprovals = approvals.data?.approvals ?? [];

  const matchesCity = (name?: string | null) =>
    scope === "all" || (name ?? "").trim().toLowerCase() === city.trim().toLowerCase();

  const visibleJobs = allJobs.filter((j) => matchesCity(j.inputs?.city));
  const visibleApprovals = allApprovals.filter((a) => matchesCity(a.city));

  const pendingApprovals = visibleApprovals.filter((a) => a.status === "pending");
  const decidedApprovals = visibleApprovals.filter((a) => a.status !== "pending");
  const activeJobs = visibleJobs.filter((j) => j.status === "queued" || j.status === "running");
  const otherCityPendingCount = allApprovals.filter(
    (a) => a.status === "pending" && a.city.trim().toLowerCase() !== city.trim().toLowerCase(),
  ).length;

  const overallStatus = useMemo(() => {
    if (health.isError) return { label: "Connection issue", color: "#FCA5A5", bg: "rgba(239,68,68,0.18)" };
    if (pendingApprovals.length > 0) {
      return {
        label: `${pendingApprovals.length} waiting for review`,
        color: "#FCD34D",
        bg: "rgba(245,158,11,0.18)",
      };
    }
    if (activeJobs.length > 0) {
      return {
        label: `${activeJobs.length} in progress`,
        color: "#93C5FD",
        bg: "rgba(59,130,246,0.18)",
      };
    }
    return { label: "All ready", color: "#86EFAC", bg: "rgba(34,197,94,0.18)" };
  }, [health.isError, pendingApprovals.length, activeJobs.length]);

  const submitQuestion = (q: string) => {
    const trimmed = q.trim();
    if (!trimmed) return;
    setQuestion(trimmed);
    ask.mutate(trimmed);
  };

  return (
    <div data-testid="ai-operations-center" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* STEP 1: Simple Assistant & 3 Clear Actions */}
      <section style={glassPanel}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
          <div>
            <h2 style={{ margin: 0, fontSize: 22, color: "#FFFFFF" }}>How can I help with {city}?</h2>
            <p style={{ margin: "4px 0 0", fontSize: 14, color: "#CBD5E1" }}>
              Ask a question about heat in {city}, or start a cooling plan below.
            </p>
          </div>
          <span
            style={{
              padding: "6px 14px",
              borderRadius: 999,
              fontSize: 12.5,
              fontWeight: 700,
              color: overallStatus.color,
              background: overallStatus.bg,
              border: `1px solid ${overallStatus.color}66`,
              whiteSpace: "nowrap",
            }}
          >
            {overallStatus.label}
          </span>
        </div>

        {/* Question Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuestion(question);
          }}
          style={{ display: "flex", gap: 8, marginTop: 14, flexWrap: "wrap" }}
        >
          <input
            id="ops-question-input"
            name="ops-question"
            aria-label={`Ask a question about ${city}`}
            placeholder={`Example: Why is ${city} hot and which areas need cooling first?`}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            style={{
              flex: 1,
              minWidth: 240,
              padding: "11px 14px",
              borderRadius: 10,
              fontSize: 14,
              color: "#FFFFFF",
              background: "rgba(15, 23, 42, 0.9)",
              border: "1px solid rgba(148, 163, 184, 0.35)",
            }}
          />
          <button
            type="submit"
            disabled={ask.isPending}
            style={{
              padding: "11px 18px",
              borderRadius: 10,
              fontSize: 14,
              fontWeight: 700,
              cursor: "pointer",
              color: "#0F172A",
              background: "#38BDF8",
              border: "none",
            }}
          >
            {ask.isPending ? "Thinking…" : "Ask"}
          </button>
        </form>

        {/* One-Click Example Questions */}
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 10 }}>
          {[
            `Why is ${city} hot?`,
            `Which areas need cooling first?`,
            `What cooling steps work best here?`,
          ].map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => submitQuestion(prompt)}
              style={{
                padding: "5px 11px",
                borderRadius: 999,
                fontSize: 12,
                color: "#E2E8F0",
                background: "rgba(255, 255, 255, 0.06)",
                border: "1px solid rgba(148, 163, 184, 0.25)",
                cursor: "pointer",
              }}
            >
              {prompt}
            </button>
          ))}
        </div>

        {/* Inline Answer */}
        {ask.data && (
          <div
            style={{
              marginTop: 14,
              padding: 14,
              borderRadius: 10,
              background: "rgba(15, 23, 42, 0.88)",
              border: "1px solid rgba(56, 189, 248, 0.35)",
              fontSize: 14,
              lineHeight: 1.55,
              color: "#F1F5F9",
            }}
          >
            <div>{ask.data.answer}</div>
            {ask.data.sources?.length > 0 && (
              <details style={{ marginTop: 10 }}>
                <summary style={{ cursor: "pointer", fontSize: 12, color: "#93C5FD" }}>
                  View sources ({ask.data.sources.length})
                </summary>
                <div style={{ display: "grid", gap: 6, marginTop: 8 }}>
                  {ask.data.sources.map((s) => (
                    <div
                      key={s.id}
                      style={{
                        fontSize: 12,
                        padding: 8,
                        borderRadius: 6,
                        background: "rgba(2, 6, 23, 0.6)",
                        color: "#CBD5E1",
                      }}
                    >
                      <strong style={{ color: "#FFFFFF" }}>{s.title}:</strong> {s.snippet}
                    </div>
                  ))}
                </div>
              </details>
            )}
          </div>
        )}

        {/* 3 Clear Primary Actions */}
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 16, paddingTop: 14, borderTop: "1px solid rgba(148, 163, 184, 0.16)" }}>
          <button
            type="button"
            disabled={createPlan.isPending}
            onClick={() => createPlan.mutate()}
            style={{
              padding: "10px 16px",
              borderRadius: 10,
              fontSize: 13.5,
              fontWeight: 700,
              cursor: "pointer",
              background: "rgba(168, 85, 247, 0.28)",
              border: "1px solid rgba(216, 180, 254, 0.55)",
              color: "#F5F3FF",
            }}
          >
            {createPlan.isPending ? "Creating plan…" : "Create Cooling Plan"}
          </button>
          <a
            href={`#/map?city=${encodeURIComponent(city)}`}
            style={{
              padding: "10px 16px",
              borderRadius: 10,
              fontSize: 13.5,
              fontWeight: 600,
              textDecoration: "none",
              background: "rgba(255, 255, 255, 0.06)",
              border: "1px solid rgba(148, 163, 184, 0.3)",
              color: "#F1F5F9",
            }}
          >
            Open Heat Map
          </a>
          <a
            href={`#/reports?city=${encodeURIComponent(city)}`}
            style={{
              padding: "10px 16px",
              borderRadius: 10,
              fontSize: 13.5,
              fontWeight: 600,
              textDecoration: "none",
              background: "rgba(255, 255, 255, 0.06)",
              border: "1px solid rgba(148, 163, 184, 0.3)",
              color: "#F1F5F9",
            }}
          >
            Download Report
          </a>
        </div>

        {feedback && (
          <div
            role="status"
            style={{
              marginTop: 12,
              padding: "9px 12px",
              borderRadius: 8,
              fontSize: 13,
              background:
                feedback.tone === "err"
                  ? "rgba(239, 68, 68, 0.2)"
                  : "rgba(34, 197, 94, 0.16)",
              border: `1px solid ${feedback.tone === "err" ? "rgba(252,165,165,0.45)" : "rgba(134,239,172,0.4)"}`,
              color: "#F8FAFC",
            }}
          >
            {feedback.text}
          </div>
        )}
      </section>

      {/* STEP 2: Single Clean Tabbed View (Defaults to Selected City Only) */}
      <section style={glassPanel}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap", marginBottom: 14 }}>
          <div role="tablist" style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            {(
              [
                { key: "review", label: "Needs Review", count: pendingApprovals.length, accent: "#FCD34D" },
                { key: "activity", label: "Activity", count: activeJobs.length + Math.min(visibleJobs.length - activeJobs.length, 5), accent: "#93C5FD" },
                { key: "decisions", label: "Saved Decisions", count: decidedApprovals.length, accent: "#86EFAC" },
              ] as const
            ).map((tab) => {
              const selected = activeTab === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => setActiveTab(tab.key)}
                  style={{
                    padding: "8px 14px",
                    borderRadius: 9,
                    fontSize: 13.5,
                    fontWeight: selected ? 700 : 500,
                    cursor: "pointer",
                    color: selected ? "#FFFFFF" : "#CBD5E1",
                    background: selected ? "rgba(56, 189, 248, 0.22)" : "transparent",
                    border: selected ? "1px solid rgba(56, 189, 248, 0.55)" : "1px solid rgba(148, 163, 184, 0.2)",
                  }}
                >
                  {tab.label}{" "}
                  <span style={{ color: selected ? tab.accent : "#94A3B8", fontWeight: 700 }}>({tab.count})</span>
                </button>
              );
            })}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12.5 }}>
            <button
              type="button"
              onClick={() => setScope("city")}
              style={{
                padding: "5px 11px",
                borderRadius: 7,
                cursor: "pointer",
                fontWeight: scope === "city" ? 700 : 500,
                color: scope === "city" ? "#FFFFFF" : "#94A3B8",
                background: scope === "city" ? "rgba(255,255,255,0.14)" : "transparent",
                border: "1px solid rgba(148,163,184,0.25)",
              }}
            >
              {city} only
            </button>
            <button
              type="button"
              onClick={() => setScope("all")}
              style={{
                padding: "5px 11px",
                borderRadius: 7,
                cursor: "pointer",
                fontWeight: scope === "all" ? 700 : 500,
                color: scope === "all" ? "#FFFFFF" : "#94A3B8",
                background: scope === "all" ? "rgba(255,255,255,0.14)" : "transparent",
                border: "1px solid rgba(148,163,184,0.25)",
              }}
            >
              All cities
            </button>
          </div>
        </div>

        {/* TAB 1: NEEDS REVIEW */}
        {activeTab === "review" && (
          <div data-testid="ops-attention-needed" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {approvals.isLoading && <p style={{ margin: 0, color: "#CBD5E1" }}>Loading items to review…</p>}
            {!approvals.isLoading && pendingApprovals.length === 0 && (
              <div style={{ padding: 14, borderRadius: 10, background: "rgba(34,197,94,0.1)", border: "1px solid rgba(134,239,172,0.28)", color: "#E2E8F0", fontSize: 13.5 }}>
                Nothing needs your review for <strong>{scope === "city" ? city : "any city"}</strong> right now.
                {scope === "city" && otherCityPendingCount > 0 && (
                  <>
                    {" "}
                    <button
                      type="button"
                      onClick={() => setScope("all")}
                      style={{
                        background: "none",
                        border: "none",
                        color: "#7DD3FC",
                        textDecoration: "underline",
                        cursor: "pointer",
                        padding: 0,
                        fontSize: 13.5,
                      }}
                    >
                      View {otherCityPendingCount} item{otherCityPendingCount === 1 ? "" : "s"} from other cities
                    </button>
                  </>
                )}
              </div>
            )}
            {pendingApprovals.map((a) => (
              <div
                key={a.id}
                style={{
                  padding: 14,
                  borderRadius: 10,
                  background: "rgba(15, 23, 42, 0.78)",
                  border: "1px solid rgba(252, 211, 77, 0.4)",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 12,
                }}
              >
                <div>
                  <div style={{ fontSize: 14.5, fontWeight: 700, color: "#FFFFFF" }}>
                    {a.city} · Cooling Plan
                  </div>
                  <div style={{ fontSize: 13, color: "#CBD5E1", marginTop: 2 }}>
                    {friendlySummary(a.summary)} · <span style={{ color: "#94A3B8" }}>{formatDate(a.created_at)}</span>
                  </div>
                </div>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button
                    type="button"
                    disabled={decide.isPending}
                    onClick={() => decide.mutate({ id: a.id, decision: "approved" })}
                    style={{ padding: "7px 14px", borderRadius: 8, fontWeight: 700, cursor: "pointer", background: "rgba(34,197,94,0.28)", border: "1px solid #86EFAC", color: "#ECFDF5" }}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    disabled={decide.isPending}
                    onClick={() => decide.mutate({ id: a.id, decision: "changes_requested" })}
                    style={{ padding: "7px 14px", borderRadius: 8, fontWeight: 600, cursor: "pointer", background: "rgba(245,158,11,0.2)", border: "1px solid #FCD34D", color: "#FFFBEB" }}
                  >
                    Ask for Changes
                  </button>
                  <button
                    type="button"
                    disabled={decide.isPending}
                    onClick={() => decide.mutate({ id: a.id, decision: "rejected" })}
                    style={{ padding: "7px 14px", borderRadius: 8, fontWeight: 600, cursor: "pointer", background: "rgba(239,68,68,0.2)", border: "1px solid #FCA5A5", color: "#FEF2F2" }}
                  >
                    Decline
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* TAB 2: UNIFIED ACTIVITY */}
        {activeTab === "activity" && (
          <div data-testid="ops-recent-activities" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {visibleJobs.length === 0 ? (
              <p style={{ margin: 0, color: "#CBD5E1", fontSize: 13.5 }}>
                No recent tasks for {scope === "city" ? city : "any city"} yet.
              </p>
            ) : (
              [...activeJobs, ...visibleJobs.filter((j) => j.status !== "queued" && j.status !== "running").slice(0, 6)].map((j) => (
                <div
                  key={j.id}
                  style={{
                    padding: "11px 14px",
                    borderRadius: 10,
                    background: "rgba(15, 23, 42, 0.72)",
                    border: "1px solid rgba(148, 163, 184, 0.2)",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <span style={{ fontSize: 13.5, fontWeight: 600, color: "#F1F5F9" }}>
                      {friendlyJobTitle(j.kind)}{j.inputs?.city ? ` · ${j.inputs.city}` : ""}
                    </span>
                    <span
                      style={{
                        fontSize: 12,
                        fontWeight: 600,
                        color:
                          j.status === "failed" || j.status === "error"
                            ? "#FCA5A5"
                            : j.status === "queued" || j.status === "running"
                              ? "#93C5FD"
                              : "#86EFAC",
                      }}
                    >
                      {friendlyStatus(j.status)} · {formatDate(j.updated_at || j.created_at)}
                    </span>
                  </div>
                  {typeof j.progress === "number" && j.progress > 0 && (j.status === "queued" || j.status === "running") && (
                    <div style={{ marginTop: 8, height: 5, borderRadius: 999, background: "rgba(255,255,255,0.12)", overflow: "hidden" }}>
                      <div style={{ width: `${Math.min(100, j.progress)}%`, height: "100%", background: "#38BDF8" }} />
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {/* TAB 3: SAVED DECISIONS */}
        {activeTab === "decisions" && (
          <div data-testid="ops-reports-history" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {decidedApprovals.length === 0 ? (
              <p style={{ margin: 0, color: "#CBD5E1", fontSize: 13.5 }}>
                No saved decisions for {scope === "city" ? city : "any city"} yet.
              </p>
            ) : (
              decidedApprovals.slice(0, 8).map((a) => (
                <div
                  key={a.id}
                  style={{
                    padding: "11px 14px",
                    borderRadius: 10,
                    background: "rgba(15, 23, 42, 0.72)",
                    border: "1px solid rgba(148, 163, 184, 0.2)",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 10,
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <strong style={{ fontSize: 13.5, color: "#F1F5F9" }}>{a.city} · {friendlySummary(a.summary)}</strong>
                    <div style={{ fontSize: 12, color: "#94A3B8", marginTop: 2 }}>{formatDate(a.decided_at || a.created_at)}</div>
                  </div>
                  <span
                    style={{
                      fontSize: 12,
                      fontWeight: 700,
                      color: a.status === "approved" ? "#86EFAC" : a.status === "rejected" ? "#FCA5A5" : "#FCD34D",
                    }}
                  >
                    {friendlyStatus(a.status)}
                  </span>
                </div>
              ))
            )}
          </div>
        )}
      </section>

      {/* Quiet Footer: More Pages + Collapsed Technical Details */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, fontSize: 12.5, color: "#CBD5E1", padding: "0 4px" }}>
        <div style={{ display: "flex", gap: 14, flexWrap: "wrap" }}>
          <span>Jump to:</span>
          <a href={`#/prediction?city=${encodeURIComponent(city)}`} style={{ color: "#7DD3FC", textDecoration: "none" }}>Heat Analytics</a>
          <a href={`#/environmental?city=${encodeURIComponent(city)}`} style={{ color: "#7DD3FC", textDecoration: "none" }}>Environmental Drivers</a>
          <a href={`#/risk?city=${encodeURIComponent(city)}`} style={{ color: "#7DD3FC", textDecoration: "none" }}>Heat Risk</a>
          <a href={`#/simulator?city=${encodeURIComponent(city)}`} style={{ color: "#7DD3FC", textDecoration: "none" }}>3D Cooling Preview</a>
        </div>

        <details style={{ color: "#94A3B8" }}>
          <summary style={{ cursor: "pointer" }}>Advanced System Details</summary>
          <div style={{ marginTop: 8, padding: 12, borderRadius: 10, background: "rgba(6, 16, 36, 0.9)", border: "1px solid rgba(148,163,184,0.22)", minWidth: 260 }}>
            <div style={{ marginBottom: 6 }}>
              Status: <strong style={{ color: "#F1F5F9" }}>{health.data?.status ?? (health.isError ? "unreachable" : "checking…")}</strong> · Modules: <strong style={{ color: "#F1F5F9" }}>{registry.data?.modules?.length ?? 0}</strong>
            </div>
            {(registry.data?.modules ?? []).map((m) => (
              <div key={m.module} style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "2px 0", fontSize: 11.5 }}>
                <span>{m.module}</span>
                <span style={{ color: m.status === "ready" ? "#86EFAC" : "#FCD34D" }}>{m.status}</span>
              </div>
            ))}
          </div>
        </details>
      </div>
    </div>
  );
};
