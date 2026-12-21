import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "../../services/apiClient";

interface AssessmentProvenanceSource {
  name: string;
  kind: string;
  retrieved_at?: string | null;
  period?: string | null;
  reference_year?: number | null;
  verified?: boolean;
  used_for_allocation?: boolean;
  metric_type?: string;
  freshness?: string;
}

interface AssessmentGeography {
  weather_sampling_points?: string;
  administrative_boundaries?: {
    available: boolean;
    verified: boolean;
    used_for_allocation: boolean;
    source: string | null;
    ward_count: number | null;
    points_inside: number | null;
    points_total: number;
    legal_status: string;
    geographic_scope: string;
    spatial_coverage: string;
    summary: string;
    limitations: string[];
  };
  risk_screening_areas?: string;
  intervention_sites?: string;
}

interface AssessmentProvenance {
  assessment_generated_at?: string;
  weather_retrieved_at?: string | null;
  observation_period?: string | null;
  observation_timezone?: string | null;
  forecast_period?: string | null;
  forecast_timezone?: string | null;
  satellite_acquisition_date?: string | null;
  satellite_used_in_assessment?: boolean;
  population_dataset?: string | null;
  population_reference_year?: number | null;
  risk_assessment_period?: string | null;
  freshness?: string;
  sources?: AssessmentProvenanceSource[];
  metric_distinctions?: Record<string, string>;
}

interface AssessmentRecord {
  id: string;
  generated?: string;
  headline?: string;
  evidence: string[];
  method?: string;
  ranking?: {
    metric?: string;
    highest_locations?: string[];
    highest_value_c?: number | null;
    above_mean_locations?: string[];
    sample_mean_c?: number | null;
    valid_count?: number;
    total_count?: number;
    comparison_available?: boolean;
  };
  geography?: AssessmentGeography;
  provenance?: AssessmentProvenance;
}

interface JobRecord {
  id: string;
  kind: string;
  phase?: string;
  reused?: boolean;
  outputs?: {
    report_id?: string;
    created?: string;
    digest?: string;
    headline?: string;
    assessment_id?: string;
    findings?: string[];
    lines?: string[];
    asof?: string;
    approval?: string;
    ranking?: AssessmentRecord["ranking"];
    geography?: AssessmentGeography;
    provenance?: AssessmentProvenance;
    generation_method?: string;
    sources?: AssessmentProvenanceSource[];
    is_demonstration?: boolean;
  };
  status: string;
  progress: number;
  inputs?: { request_id?: string; city?: string };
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
  evidence?: {
    assessment?: AssessmentRecord;
    ward_count?: number | null;
    boundary_status?: string;
    boundary_used_for_allocation?: boolean;
    boundary_verified?: boolean | null;
    geographic_scope?: string;
  };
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
  assessment?: AssessmentRecord;
  answer: string;
  provider?: string;
  sources: { id: string; title: string; snippet: string }[];
}

interface SavedReportPayload {
  text: string;
  report_id?: string;
  assessment_id?: string;
  created_at?: string | null;
  digest?: string | null;
  sources?: AssessmentProvenanceSource[];
  is_demonstration?: boolean;
}

interface DownloadState {
  state: "idle" | "verifying" | "downloaded" | "failed";
  message: string;
}

import {
  MapPin,
  Sun,
  ShieldCheck,
  Trees,
  FileText,
  ClipboardList,
  CheckCircle2,
  Clock,
  AlertCircle,
  ArrowUpRight,
} from "lucide-react";
import "./center.css";
const actions = [
  ["analyse", "Analyse a city", "Study local temperatures", Sun],
  [
    "hot",
    "Investigate a hot neighbourhood",
    "Find the warmest sampled area",
    MapPin,
  ],
  [
    "risk",
    "Identify areas at risk",
    "Check heat and vulnerability",
    ShieldCheck,
  ],
  ["cool", "Find cooling solutions", "Explore options for local sites", Trees],
  [
    "plan",
    "Create a city cooling action plan",
    "Prepare suggestions for review",
    ClipboardList,
  ],
  ["report", "Generate a report", "Save a city heat assessment", FileText],
] as const;
const label = (j: JobRecord) =>
  actions.find((a) => "city_" + a[0] === j.kind)?.[1] ??
  friendlyJobTitle(j.kind);
const title = (j: JobRecord) =>
  (
    ({
      city_analyse: "City temperature assessment",
      city_hot: "Hot neighbourhood check",
      city_risk: "Area risk assessment",
      city_cool: "Cooling options",
      city_plan: "Cooling action plan",
      city_report: "City heat report",
    }) as Record<string, string>
  )[j.kind] ?? friendlyJobTitle(j.kind);
function friendlyJobTitle(kind: string): string {
  const k = kind.toLowerCase();
  if (k.includes("landsat") || k.includes("satellite"))
    return "Updating satellite heat data";
  if (k.includes("heat") || k.includes("thermal"))
    return "Checking temperature patterns";
  if (k.includes("risk")) return "Checking high-risk areas";
  if (k.includes("sim") || k.includes("mitigation"))
    return "Testing cooling options";
  if (k.includes("opt")) return "Finding best cooling locations";
  if (k.includes("report")) return "Preparing report";
  return "City task";
}

function friendlySummary(summary: string): string {
  return summary
    .replace(
      /\(municipal_outline\)/gi,
      "(outline available, sampled points only — no ward allocation)",
    )
    .replace(
      /\(municipal_wards\)/gi,
      "(ward reference available, sampled points only — no ward allocation)",
    )
    .replace(
      /\(unavailable\)/gi,
      "(no ward layer registered — sampled points only)",
    )
    .replace(/Heatwise action plan/gi, "Preliminary cooling action plan");
}

function generationMethodLabel(method?: string | null): string {
  if (!method) return "Method unavailable";
  if (method === "regional_rules") return "Based on regional planning rules";
  return method;
}

function persistenceLabel(j: JobRecord): string {
  if (j.kind !== "city_report") return "Session task record";
  if (j.phase === "saving") return "Saving & verifying";
  if (j.phase === "save_failed") return "Save failed";
  if (
    j.status === "completed" &&
    j.phase === "saved" &&
    j.outputs?.report_id &&
    j.outputs?.digest
  ) {
    return "Saved and checked";
  }
  if (j.status === "completed" && j.outputs?.report_id)
    return "Saved (unverified phase)";
  if (j.status === "failed") return "Not saved";
  return "Pending save";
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
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso.slice(0, 16);
  }
}

export const AiOperationsCenter: React.FC<{ city: string }> = ({ city }) => {
  const qc = useQueryClient();
  const [question, setQuestion] = useState("");
  const [scope, setScope] = useState<"city" | "all">("city");
  const [feedback, setFeedback] = useState<{
    text: string;
    tone: "info" | "ok" | "err";
  } | null>(null);

  const health = useQuery({
    queryKey: ["ops-health"],
    queryFn: () => request<{ status: string }>("/health"),
    refetchInterval: 30_000,
  });

  const filter = scope === "city" ? "&city=" + encodeURIComponent(city) : "";
  const jobs = useQuery({
    queryKey: ["ops-jobs", filter],
    queryFn: () => request<{ jobs: JobRecord[] }>("/jobs?limit=200" + filter),
    refetchInterval: 2500,
  });

  const approvals = useQuery({
    queryKey: ["ops-approvals", filter],
    queryFn: () =>
      request<{ approvals: ApprovalRecord[] }>("/approvals?limit=200" + filter),
    refetchInterval: 2500,
  });

  const registry = useQuery({
    queryKey: ["ops-registry"],
    queryFn: () => request<{ modules: ModuleStatus[] }>("/models/registry"),
    staleTime: 60_000,
  });

  const ask = useMutation({
    mutationFn: (q: string) =>
      request<AskResponse>("/india/city/ask", { city, question: q }),
  });

  const legacy = useQuery({
    queryKey: ["previous-reports"],
    queryFn: () =>
      request<
        {
          id: string;
          city: string;
          date: string;
          is_demonstration?: boolean;
          label?: string;
        }[]
      >("/agents/previous-reports"),
  });
  const [downloads, mark] = useState<Record<string, DownloadState>>({});
  async function download(j: JobRecord) {
    const status = (state: DownloadState["state"], message: string) =>
      mark((old) => ({ ...old, [j.id]: { state, message } }));
    status("verifying", "Checking your report…");
    try {
      const payload = await request<SavedReportPayload>(
        "/agents/city-report/" + j.id,
      );
      const bytes = new TextEncoder().encode(payload.text);
      const hash = Array.from(
        new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
        (n) => n.toString(16).padStart(2, "0"),
      ).join("");
      if (hash !== j.outputs?.digest) throw Error("Digest mismatch");
      if (payload.digest && payload.digest !== j.outputs?.digest)
        throw Error("Saved digest mismatch");
      if (
        payload.assessment_id &&
        j.outputs?.assessment_id &&
        payload.assessment_id !== j.outputs.assessment_id
      ) {
        throw Error("Assessment ID mismatch");
      }
      if (payload.report_id && payload.report_id !== j.id)
        throw Error("Report ID mismatch");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([bytes], { type: "text/plain;charset=utf-8" }),
      );
      a.download = "Heatwise-" + j.inputs?.city + "-" + j.id + ".txt";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      status("downloaded", "Report checked. Download started.");
    } catch {
      status("failed", "Could not verify saved report contents. Please retry.");
    }
  }
  const [latest, setLatest] = useState<string>();
  const reportKey = "heatwise-report-" + city;
  const run = useMutation({
    mutationFn: (action: string) => {
      let request_id;
      if (action === "report") {
        request_id = sessionStorage.getItem(reportKey) ?? crypto.randomUUID();
        sessionStorage.setItem(reportKey, request_id);
      }
      return request<JobRecord>("/agents/city-task", {
        city,
        action,
        request_id,
      });
    },
    onSuccess: (data, action) => {
      setLatest(data.id);
      setScope("city");
      if (action === "report" && data?.reused) {
        setFeedback({
          text:
            data.phase === "saved"
              ? "Your report is already saved."
              : "Checking your previous report request…",
          tone: "info",
        });
      } else {
        setFeedback(null);
      }
      void qc.invalidateQueries({ queryKey: ["ops-jobs"] });
    },
    onError: () =>
      setFeedback({
        text: "Something went wrong. Please try again.",
        tone: "err",
      }),
  });
  const decide = useMutation({
    mutationFn: ({
      id,
      decision,
    }: {
      id: string;
      decision: "approved" | "changes_requested" | "rejected";
    }) =>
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
      setFeedback({
        text: `Saved: ${friendlyStatus(vars.decision)}.`,
        tone: "ok",
      });
      void qc.invalidateQueries({ queryKey: ["ops-approvals"] });
    },
    onError: () => {
      void qc.invalidateQueries({ queryKey: ["ops-approvals"] });
      setFeedback({
        text: "We couldn’t confirm your decision. Check the latest review status before trying again.",
        tone: "err",
      });
    },
  });

  const allJobs = jobs.data?.jobs ?? [];
  const allApprovals = approvals.data?.approvals ?? [];

  const matchesCity = (name?: string | null) =>
    scope === "all" ||
    (name ?? "").trim().toLowerCase() === city.trim().toLowerCase();

  const visibleJobs = allJobs.filter((j) => matchesCity(j.inputs?.city));
  const visibleApprovals = allApprovals.filter((a) => matchesCity(a.city));

  const pendingApprovals = visibleApprovals.filter(
    (a) => a.status === "pending",
  );
  const decidedApprovals = visibleApprovals.filter(
    (a) => a.status !== "pending",
  );
  const activeJobs = visibleJobs.filter(
    (j) => j.status === "queued" || j.status === "running",
  );

  const done = visibleJobs.filter((j) =>
    ["completed", "done"].includes(j.status),
  );
  const failed = visibleJobs.filter((j) =>
    ["failed", "error"].includes(j.status),
  );
  React.useEffect(() => {
    const key = sessionStorage.getItem(reportKey);
    if (
      key &&
      allJobs.some(
        (j) => j.inputs?.request_id === key && j.status === "completed",
      )
    )
      sessionStorage.removeItem(reportKey);
  }, [allJobs, reportKey]);
  const reports = done.filter((j) => j.kind === "city_report");
  const old = (legacy.data ?? []).filter((r) => matchesCity(r.city));
  const loading = [health, approvals, jobs, legacy].some((q) => q.isPending);
  const bad =
    [health, approvals, jobs, legacy].some((q) => q.isError) ||
    (!!health.data && health.data.status !== "ok");
  const busy =
    run.isPending || activeJobs.length > 0 || ask.isPending || decide.isPending;
  const attention = pendingApprovals.length;
  const status = bad
    ? "Something went wrong"
    : loading
      ? "Checking city information…"
      : attention
        ? "Action needed"
        : busy
          ? "Working on your request"
          : "All systems working";
  const timeline = [
    ...visibleJobs.map((j) => ({
      at: j.updated_at,
      text:
        title(j) +
        " · " +
        (j.inputs?.city ?? "City not specified") +
        " · " +
        friendlyStatus(j.status),
    })),
    ...visibleApprovals.map((a) => ({
      at: a.decided_at ?? a.created_at,
      text:
        a.city +
        " cooling plan · " +
        (a.status === "pending"
          ? "Awaiting your review"
          : friendlyStatus(a.status)),
    })),
    ...old.map((r) => ({
      at: r.date,
      text: r.city + " · Saved demonstration report",
    })),
  ].sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  const recent = done.find((j) => j.id === latest);
  function results(j: JobRecord, expanded = false) {
    const lines = j.outputs?.lines;
    const name = title(j) + " · " + j.inputs?.city;
    const date = formatDate(j.updated_at);
    if (!Array.isArray(lines))
      return (
        <p key={j.id}>
          {name} · {date} · No saved details
        </p>
      );
    const prov = j.outputs?.provenance;
    const binfo = j.outputs?.geography?.administrative_boundaries;
    const dl = downloads[j.id];
    const sourceNames = (j.outputs?.sources ?? prov?.sources ?? [])
      .map((s) => s.name)
      .filter(Boolean)
      .join(" · ");
    const text = [
      name,
      date,
      j.outputs?.report_id ? "Report ID: " + j.id : "",
      j.outputs?.assessment_id
        ? "Assessment ID: " + j.outputs.assessment_id
        : "",
      "Weather retrieved " + formatDate(j.outputs?.asof),
      sourceNames,
      ...lines,
    ]
      .filter(Boolean)
      .join("\n");
    return (
      <details key={j.id} open={expanded}>
        <summary>
          {name} · {date}
        </summary>
        <p>{j.outputs?.headline ?? lines[0]}</p>
        {j.outputs?.findings && (
          <ul>
            {j.outputs.findings.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
        )}
        {j.kind.startsWith("city_") && (
          <p>
            These readings describe sample points, not whole wards.{" "}
            {prov?.weather_retrieved_at && (
              <>Weather checked {formatDate(prov.weather_retrieved_at)}.</>
            )}
          </p>
        )}
        {["city_risk", "city_report"].includes(j.kind) && (
          <p>Risk period · {prov?.risk_assessment_period ?? "Unavailable"}</p>
        )}
        {["city_plan", "city_cool", "city_report"].includes(j.kind) && (
          <p>
            {generationMethodLabel(j.outputs?.generation_method)}. These ideas
            need site checks. Confirm access, permissions, water, cost and
            upkeep. Cooling benefits haven’t been measured.
          </p>
        )}
        {j.kind === "city_report" && <p>{persistenceLabel(j)}</p>}
        <details>
          <summary>Sources, dates and full assessment</summary>
          <p>
            {j.outputs?.report_id && (
              <>
                Report ID: <code>{j.id}</code> ·{" "}
              </>
            )}
            {j.outputs?.assessment_id && (
              <>
                Assessment ID: <code>{j.outputs.assessment_id}</code> · Created{" "}
                {formatDate(j.outputs.created)}{" "}
              </>
            )}
          </p>
          {j.kind === "city_report" && (
            <p>
              <small>
                Generation: {friendlyStatus(j.status)} · Persistence:{" "}
                {persistenceLabel(j)} · Download: {dl?.state ?? "Not requested"}
              </small>
            </p>
          )}
          <p>
            <small>
              Method: {generationMethodLabel(j.outputs?.generation_method)}
            </small>
          </p>
          {sourceNames && (
            <p>
              <small>Data sources: {sourceNames}</small>
            </p>
          )}
          {prov && (
            <p>
              <small>
                Observation: {prov.observation_period ?? "unavailable"}
                {prov.observation_timezone
                  ? ` ${prov.observation_timezone}`
                  : ""}{" "}
                · Forecast period: {prov.forecast_period ?? "unavailable"} ·
                Satellite acquired:{" "}
                {prov.satellite_acquisition_date ??
                  "Not used in this weather assessment"}{" "}
                · Population year: {prov.population_reference_year ?? "unknown"}{" "}
                · Freshness: {prov.freshness ?? "unknown"}
              </small>
            </p>
          )}
          {binfo && (
            <p>
              <small>
                Geographic scope: {binfo.geographic_scope} · Boundary available:{" "}
                {binfo.available ? "Yes" : "No"} · Verified:{" "}
                {binfo.verified ? "Yes" : "No"} · Used for allocation:{" "}
                {binfo.used_for_allocation ? "Yes" : "No"}
              </small>
            </p>
          )}
          {lines.map((l, i) => (
            <p key={i}>{l}</p>
          ))}
        </details>
        {j.outputs?.report_id ? (
          <>
            <button
              disabled={dl?.state === "verifying"}
              onClick={() => void download(j)}
            >
              {dl?.state === "verifying"
                ? "Verifying report…"
                : "Download saved report (.txt)"}
            </button>
            <span role="status">{dl?.message}</span>
          </>
        ) : (
          <a
            href={"data:text/plain;charset=utf-8," + encodeURIComponent(text)}
            download={name + ".txt"}
          >
            Download summary (.txt)
          </a>
        )}
      </details>
    );
  }
  return (
    <div className="climate-center">
      <header>
        <div>
          <small>HEATWISE / {city}</small>
          <h2>Your climate assistant</h2>
          <span role="status">{status}</span>
        </div>
        <select
          aria-label="Activity area"
          value={scope}
          onChange={(e) => setScope(e.target.value === "city" ? "city" : "all")}
        >
          <option value="city">{city}</option>
          <option value="all">All cities</option>
        </select>
      </header>
      {bad && (
        <p role="alert">
          Some information is unavailable.{" "}
          <button
            onClick={() =>
              [jobs, approvals, legacy, health].forEach((q) => void q.refetch())
            }
          >
            Try again
          </button>
        </p>
      )}
      <div className="cl-stats">
        {(
          [
            ["Completed", done.length, CheckCircle2],
            ["In progress", activeJobs.length, Clock],
            ["Awaiting your review", attention, AlertCircle],
            ["Reports", reports.length, FileText],
          ] as const
        ).map(([text, n, Icon]) => (
          <div key={text}>
            <Icon size={19} />
            <strong>{loading || bad ? "—" : n}</strong>
            {text}
          </div>
        ))}
      </div>
      <small>Showing up to 200 recent tasks and reviews</small>
      {reports[0]?.outputs?.report_id && (
        <p role="status">
          Latest saved report · {reports[0].inputs?.city} ·{" "}
          {formatDate(reports[0].updated_at)}
        </p>
      )}
      <h3>What would you like to do in {city}?</h3>
      <div className="cl-actions">
        {actions.map(([id, name, desc, Icon]) => (
          <button
            key={id}
            disabled={
              run.isPending ||
              activeJobs.some(
                (j) => j.inputs?.city === city && j.kind === "city_" + id,
              )
            }
            onClick={() => run.mutate(id)}
          >
            <Icon />
            <ArrowUpRight size={15} />
            <b>{name}</b>
            {desc}
          </button>
        ))}
      </div>
      {feedback && (
        <p role={feedback.tone === "err" ? "alert" : "status"}>
          {feedback.text}
        </p>
      )}
      {recent && (
        <section className="cl-answer">
          <h3>Your latest result</h3>
          {results(recent, true)}
        </section>
      )}
      {failed.some((j) => j.id === latest) && (
        <p role="alert">We couldn’t finish your request. Please try again.</p>
      )}
      {(attention > 0 || approvals.isError) && (
        <section className={attention ? "cl-review" : ""}>
          <h3>Your attention needed</h3>
          {approvals.isPending
            ? "Checking reviews…"
            : approvals.isError
              ? "Reviews unavailable."
              : !attention
                ? "No decisions waiting."
                : pendingApprovals.map((a) => {
                    const plan = done.find((j) => j.outputs?.approval === a.id);
                    const binfo =
                      a.evidence?.assessment?.geography
                        ?.administrative_boundaries;
                    return (
                      <article key={a.id}>
                        <b>{a.city} · Awaiting your review</b>
                        <p>{friendlySummary(a.summary)}</p>
                        {(plan?.outputs?.findings ?? []).map((line, i) => (
                          <p key={i}>{line}</p>
                        ))}
                        <p>
                          Preliminary ideas only. Check access, permissions,
                          water, costs and upkeep before choosing a site.
                        </p>
                        <details>
                          <summary>Review the evidence and assumptions</summary>
                          <p>
                            <small>
                              Geographic scope:{" "}
                              {binfo?.geographic_scope ??
                                a.evidence?.geographic_scope ??
                                "Sampled weather points only — not entire wards."}
                              {" · "}Ward allocation used:{" "}
                              {binfo?.used_for_allocation ||
                              a.evidence?.boundary_used_for_allocation
                                ? "Yes"
                                : "No"}
                              {binfo
                                ? ` · Boundary available: ${binfo.available ? "Yes" : "No"} · Verified: ${binfo.verified ? "Yes" : "No"}`
                                : ""}
                            </small>
                          </p>
                          <p>
                            <small>
                              {generationMethodLabel(
                                plan?.outputs?.generation_method,
                              )}
                              . Not verified implementation sites. Unverified:
                              land access, permissions, water availability,
                              costs, maintenance.
                            </small>
                          </p>
                          {plan?.outputs?.lines?.map((line, i) => (
                            <p key={i}>{line}</p>
                          ))}
                        </details>
                        {(
                          ["approved", "changes_requested", "rejected"] as const
                        ).map((decision, i) => (
                          <button
                            key={decision}
                            disabled={decide.isPending}
                            onClick={() =>
                              decide.mutate({ id: a.id, decision })
                            }
                          >
                            {["Approve", "Request changes", "Reject"][i]}
                          </button>
                        ))}
                      </article>
                    );
                  })}
        </section>
      )}
      {busy && (
        <section aria-live="polite">
          <h3>Currently working on</h3>
          {jobs.isPending
            ? "Checking tasks…"
            : jobs.isError
              ? "Tasks unavailable."
              : !busy
                ? "No tasks in progress."
                : run.isPending
                  ? "Starting your request…"
                  : ask.isPending
                    ? "Looking up your question…"
                    : decide.isPending
                      ? "Saving your decision…"
                      : null}
          {activeJobs.map((j) => (
            <article key={j.id}>
              <b>
                {title(j)} · {j.inputs?.city}
              </b>
              <p>
                {j.phase === "saving"
                  ? "Saving and verifying report…"
                  : j.kind === "city_report" && j.status === "running"
                    ? "Preparing report…"
                    : j.status === "queued"
                      ? "Waiting to start"
                      : j.kind.startsWith("city_")
                        ? j.progress === 50
                          ? "City information collected. Next, " +
                            label(j).toLowerCase() +
                            "."
                          : "Collecting city information. Next, " +
                            label(j).toLowerCase() +
                            "."
                        : "Working on your request"}
              </p>
              {j.progress > 0 && (
                <progress aria-label={title(j)} max={100} value={j.progress} />
              )}
            </article>
          ))}
        </section>
      )}
      <section>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (question.trim()) ask.mutate(question.trim());
          }}
        >
          <input
            aria-label="Ask about your city"
            placeholder={"Ask about heat in " + city}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button disabled={ask.isPending || !question.trim()}>
            Ask Heatwise
          </button>
        </form>
        {ask.isError && (
          <p role="alert">Something went wrong. Try asking again.</p>
        )}
        {ask.data && (
          <>
            <p>{ask.data.answer}</p>
            <details>
              <summary>Where this information came from</summary>
              {ask.data.assessment?.provenance && (
                <p>
                  <small>
                    Generated:{" "}
                    {formatDate(
                      ask.data.assessment.provenance.assessment_generated_at,
                    )}{" "}
                    · Weather retrieved:{" "}
                    {formatDate(
                      ask.data.assessment.provenance.weather_retrieved_at,
                    )}{" "}
                    · Observation:{" "}
                    {ask.data.assessment.provenance.observation_period ??
                      "unavailable"}{" "}
                    · Forecast period:{" "}
                    {ask.data.assessment.provenance.forecast_period ??
                      "unavailable"}{" "}
                    · Satellite acquired:{" "}
                    {ask.data.assessment.provenance
                      .satellite_acquisition_date ??
                      "Not used in this weather assessment"}{" "}
                    · Population year:{" "}
                    {ask.data.assessment.provenance.population_reference_year ??
                      "unknown"}
                  </small>
                </p>
              )}
              {ask.data.assessment?.evidence.map((line) => (
                <p key={line}>{line}</p>
              ))}
              {ask.data.sources?.map((v) => (
                <p key={v.id}>
                  {v.title} · {v.snippet}
                </p>
              ))}
            </details>
          </>
        )}
      </section>
      <div className="cl-columns">
        <section>
          <h3>Reports and history</h3>
          {loading
            ? "Loading history…"
            : bad
              ? "Some records may be unavailable."
              : !done.length && !old.length && !decidedApprovals.length
                ? "No saved assessments yet."
                : null}
          {reports.map((j) => results(j))}
          {old.length > 0 && (
            <details>
              <summary>Example reports · demonstration data</summary>
              {old.map((r) => (
                <p key={r.id}>
                  <a
                    href={
                      "/api/reports/" + encodeURIComponent(r.id) + "/markdown"
                    }
                  >
                    Download demonstration export (.md) · {r.city} ·{" "}
                    {formatDate(r.date)}
                  </a>
                </p>
              ))}
            </details>
          )}
          {done.filter((j) => j.kind !== "city_report").map((j) => results(j))}
          {decidedApprovals.map((a) => (
            <details key={a.id}>
              <summary>
                {a.city} · {friendlyStatus(a.status)} ·{" "}
                {formatDate(a.decided_at)}
              </summary>
              {friendlySummary(a.summary)}
            </details>
          ))}
          {failed.map((j) => (
            <p key={j.id}>
              {title(j)} · {j.inputs?.city} ·{" "}
              {j.phase === "save_failed" ? "Save failed" : "Failed"} · Please
              try again.
            </p>
          ))}
        </section>
        <section>
          <h3>Recent activities</h3>
          {!timeline.length && !loading && !bad && "No recent activity."}
          {timeline.slice(0, 12).map((v, i) => (
            <article key={i}>
              <small>{formatDate(v.at)}</small>
              <div>{v.text}</div>
            </article>
          ))}
        </section>
      </div>
      <details>
        <summary>Data Quality &amp; Scientific Limitations</summary>
        <p>
          <strong>36-city data coverage:</strong> All 36 cities have cached
          Landsat composites (single seasonal composite per city) and WorldPop
          2020 risk grids. 25/36 cities have OpenStreetMap facility files. ESA
          WorldCover 2021 land-cover GeoTIFFs are available for 3/36 cities
          (Ahmedabad, Delhi, Hyderabad).
        </p>
        <p>
          <strong>Administrative boundaries:</strong> 20/36 cities have
          checksum-verified municipal ward snapshots (current legal status
          unconfirmed); 16/36 cities lack registered ward layers. Weather
          assessments use sampled points only and never allocate results to
          entire wards.
        </p>
        <p>
          <strong>Temperature types:</strong> Operations Center rankings use
          Open-Meteo apparent (feels-like 2m air) temperature, separate from 30m
          satellite land-surface temperature (LST) and historical archives.
        </p>
        <p>
          <strong>ML, DL &amp; cooling estimates:</strong> NDVI/NDBI-only ML
          models are for within-scene analysis (negative cross-city R² on
          Ahmedabad and Hyderabad). All 8 PyTorch DL architectures are
          architecture-verified awaiting training data (0 trained weights).
          Regional-rule cooling suggestions claim no measured cooling benefits;
          OR-Tools CP-SAT outputs use hypothetical literature-derived ranges.
          Land ownership, permissions, water availability, costs, and
          maintenance are unverified.
        </p>
        <p>
          <strong>Local demonstration:</strong> Synthetic demonstration exports
          are excluded from report counts. No GCP cloud deployment has been
          performed.
        </p>
      </details>
      <details>
        <summary>Advanced System Details</summary>
        <pre>
          {JSON.stringify(
            { health: health.data, registry: registry.data, jobs: visibleJobs },
            null,
            2,
          )}
        </pre>
      </details>
    </div>
  );
};
