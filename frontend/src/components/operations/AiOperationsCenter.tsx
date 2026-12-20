import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "../../services/apiClient";

interface JobRecord {
  id: string;
  kind: string;
  phase?: string;
  outputs?: {
    report_id?: string;
    created?: string;
    digest?: string;
    headline?: string;
    assessment_id?: string;
    lines?: string[];
    asof?: string;
    approval?: string;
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

interface AskResponse { assessment?:{evidence:string[]};
  answer: string;
  sources: { id: string; title: string; snippet: string }[];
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
    .replace(/\(municipal_outline\)/gi, "(outline available, use unconfirmed)")
    .replace(
      /\(municipal_wards\)/gi,
      "(ward reference available, use unconfirmed)",
    )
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
      request<{ id: string; city: string; date: string }[]>(
        "/agents/previous-reports",
      ),
  });
  const [downloads, mark] = useState<Record<string, string>>({});
  async function download(j: JobRecord) {
    const status = (v: string) => mark((old) => ({ ...old, [j.id]: v }));
    status("Checking saved report…");
    try {
      const { text } = await request<{ text: string }>(
        "/agents/city-report/" + j.id,
      );
      const bytes = new TextEncoder().encode(text);
      const hash = Array.from(
        new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
        (n) => n.toString(16).padStart(2, "0"),
      ).join("");
      if (hash !== j.outputs?.digest) throw Error();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([bytes], { type: "text/plain;charset=utf-8" }),
      );
      a.download = "Heatwise-" + j.inputs?.city + "-" + j.id + ".txt";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      status(
        "Saved contents verified. Download requested. Check browser downloads.",
      );
    } catch {
      status("Could not verify the saved report. Try again.");
    }
  }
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
    onSuccess: () => {
      setScope("city");setFeedback(null);
      void jobs.refetch();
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
      setFeedback({
        text: "Could not save your decision. Please try again.",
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
        friendlyStatus(j.status) +
        (j.outputs?.headline
          ? " · " + j.outputs.headline + " · " + j.outputs.assessment_id
          : ""),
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
  function results(j: JobRecord) {
    const lines = j.outputs?.lines;
    const name = title(j) + " · " + j.inputs?.city;
    const date = formatDate(j.updated_at);
    if (!Array.isArray(lines))
      return (
        <p key={j.id}>
          {name} · {date} · No saved details
        </p>
      );
    const text = [
      name,
      date,
      "Weather retrieved " + formatDate(j.outputs?.asof),
      "Open-Meteo · Sampled locations, not ward boundaries",
      ...lines,
    ].join("\n");
    return (
      <details key={j.id}>
        <summary>
          {name} · {date}
        </summary>
        <p>
          {j.outputs?.assessment_id && (
            <>
              Assessment {j.outputs.assessment_id} · {j.outputs.created}{" "}
            </>
          )}
          {j.outputs?.report_id && <>Saved report {j.id} · </>}
          Open-Meteo · Weather retrieved {formatDate(j.outputs?.asof)}.
          Locations are samples, not ward boundaries.
        </p>
        {lines.map((l, i) => (
          <p key={i}>{l}</p>
        ))}
        {j.outputs?.report_id ? (
          <>
            <button onClick={() => void download(j)}>
              Download assessment
            </button>
            <span role="status">{downloads[j.id]}</span>
          </>
        ) : (
          <a
            href={"data:text/plain;charset=utf-8," + encodeURIComponent(text)}
            download={name + ".txt"}
          >
            Download assessment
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
      <small>Recent records · Up to 200 tasks and reviews in this view</small>
      {reports[0]?.outputs?.report_id && (
        <p role="status">
          Latest saved report · {reports[0].inputs?.city} ·{" "}
          {formatDate(reports[0].updated_at)}
        </p>
      )}
      {feedback && <p role="status">{feedback.text}</p>}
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
                  return (
                    <article key={a.id}>
                      <b>{a.city} · Awaiting your review</b>
                      <p>{friendlySummary(a.summary)}</p>
                      {plan?.outputs?.lines?.map((line, i) => (
                        <p key={i}>{line}</p>
                      ))}
                      {(
                        ["approved", "changes_requested", "rejected"] as const
                      ).map((decision, i) => (
                        <button
                          key={decision}
                          disabled={decide.isPending}
                          onClick={() => decide.mutate({ id: a.id, decision })}
                        >
                          {["Approve", "Request changes", "Reject"][i]}
                        </button>
                      ))}
                    </article>
                  );
                })}
      </section>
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
      <h3>What would you like to do in {city}?</h3>
      <div className="cl-actions">
        {actions.map(([id, name, desc, Icon]) => (
          <button
            key={id}
            disabled={
              (run.isPending && run.variables===id) ||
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
              <summary>Sources</summary>{ask.data.assessment?.evidence.map(line=><p key={line}>{line}</p>)}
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
          {reports.map(results)}
          {old.length > 0 && (
            <h4>Demonstration exports · excluded from report count</h4>
          )}
          {old.map((r) => (
            <p key={r.id}>
              <a
                href={"/api/reports/" + encodeURIComponent(r.id) + "/markdown"}
              >
                Download demonstration report · {r.city} · {formatDate(r.date)}
              </a>
            </p>
          ))}
          {done.filter((j) => j.kind !== "city_report").map(results)}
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
              {title(j)} · {j.inputs?.city} · Something went wrong. Try again.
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
