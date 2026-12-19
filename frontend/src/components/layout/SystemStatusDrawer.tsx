import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { request } from "../../services/apiClient";

interface ModuleEntry {
  module: string;
  models: string[];
  status: string;
}

interface JobEntry {
  id: string;
  kind: string;
  status: string;
  progress: number;
}

interface ApprovalEntry {
  id: string;
  city: string;
  summary: string;
  status: string;
}

export const SystemStatusDrawer: React.FC = () => {
  const [open, setOpen] = useState(false);

  const registry = useQuery({
    queryKey: ["system-model-registry"],
    queryFn: () => request<{ modules: ModuleEntry[] }>("/models/registry"),
    enabled: open,
    staleTime: 60_000,
  });

  const jobs = useQuery({
    queryKey: ["system-jobs"],
    queryFn: () => request<{ jobs: JobEntry[] }>("/jobs?limit=5"),
    enabled: open,
    refetchInterval: open ? 10_000 : false,
  });

  const approvals = useQuery({
    queryKey: ["system-approvals"],
    queryFn: () => request<{ approvals: ApprovalEntry[] }>("/approvals?limit=5"),
    enabled: open,
    refetchInterval: open ? 10_000 : false,
  });

  return (
    <>
      <button
        type="button"
        data-testid="system-status-toggle"
        onClick={() => setOpen((v) => !v)}
        style={{
          position: "fixed",
          right: 20,
          bottom: 20,
          zIndex: 900,
          padding: "9px 15px",
          borderRadius: 999,
          fontSize: 12,
          fontWeight: 700,
          letterSpacing: "0.02em",
          cursor: "pointer",
          color: "#E6F1FF",
          background: "linear-gradient(135deg, rgba(20, 62, 130, 0.72), rgba(10, 32, 72, 0.80))",
          backdropFilter: "blur(10px)",
          border: "1px solid rgba(112, 178, 255, 0.45)",
          boxShadow: "0 10px 28px rgba(0, 12, 36, 0.55)",
        }}
      >
        {open ? "Close AI Ops" : "AI & Jobs Status"}
      </button>

      {open && (
        <aside
          data-testid="system-status-drawer"
          style={{
            position: "fixed",
            right: 20,
            bottom: 66,
            width: 340,
            maxHeight: "72vh",
            overflowY: "auto",
            zIndex: 900,
            padding: 16,
            borderRadius: 14,
            color: "#E6F1FF",
            background: "linear-gradient(160deg, rgba(8, 24, 54, 0.86), rgba(5, 14, 34, 0.92))",
            backdropFilter: "blur(14px)",
            border: "1px solid rgba(96, 165, 250, 0.36)",
            boxShadow: "0 20px 52px rgba(0, 0, 0, 0.65)",
            fontSize: 12,
          }}
        >
          <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 10, color: "#93C5FD" }}>
            Live Module &amp; AI Operations
          </div>

          <div style={{ marginBottom: 12 }}>
            <div style={{ fontWeight: 600, marginBottom: 6, color: "#BFDBFE" }}>
              ML / DL / XAI Modules ({registry.data?.modules?.length ?? "…"})
            </div>
            {registry.isLoading && <div className="hw-skeleton" style={{ height: 42 }} />}
            {(registry.data?.modules ?? []).map((m) => (
              <div
                key={m.module}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  padding: "4px 0",
                  borderBottom: "1px solid rgba(96, 165, 250, 0.12)",
                }}
              >
                <span>{m.module}</span>
                <span style={{ color: m.status === "ready" ? "#86EFAC" : "#FDE047", fontWeight: 600 }}>
                  {m.status}
                </span>
              </div>
            ))}
          </div>

          <div style={{ marginBottom: 12 }}>
            <div style={{ fontWeight: 600, marginBottom: 6, color: "#BFDBFE" }}>
              Recent Jobs ({jobs.data?.jobs?.length ?? 0})
            </div>
            {(jobs.data?.jobs ?? []).length === 0 ? (
              <div className="muted">No queued jobs yet.</div>
            ) : (
              (jobs.data?.jobs ?? []).map((j) => (
                <div key={j.id} style={{ padding: "3px 0", display: "flex", justifyContent: "space-between" }}>
                  <span>{j.kind}</span>
                  <span style={{ color: "#93C5FD" }}>{j.status}</span>
                </div>
              ))
            )}
          </div>

          <div>
            <div style={{ fontWeight: 600, marginBottom: 6, color: "#BFDBFE" }}>
              HITL Approvals ({approvals.data?.approvals?.length ?? 0})
            </div>
            {(approvals.data?.approvals ?? []).length === 0 ? (
              <div className="muted">No pending approvals.</div>
            ) : (
              (approvals.data?.approvals ?? []).map((a) => (
                <div key={a.id} style={{ padding: "4px 0", borderBottom: "1px solid rgba(96, 165, 250, 0.10)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <strong>{a.city}</strong>
                    <span style={{ color: a.status === "approved" ? "#86EFAC" : "#FDE047" }}>{a.status}</span>
                  </div>
                  <div className="muted" style={{ fontSize: 11 }}>{a.summary}</div>
                </div>
              ))
            )}
          </div>
        </aside>
      )}
    </>
  );
};
