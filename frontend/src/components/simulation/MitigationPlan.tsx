import { useQuery } from "@tanstack/react-query";
import { request } from "../../services/apiClient";
import type { Screening } from "../PeopleRisk";
import { useState } from "react";
import type { Area, Dataset } from "../ExplainEvidence";
import { assess, empty, interventions, type Draft } from "./plan";
import { MitigationSimulator3D } from "./MitigationSimulator3D";
import "./planning.css";
const money = (v: number | null) =>
  v == null
    ? "Incomplete"
    : v.toLocaleString("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
      });
type Saved = { id: string; date: string; draft: Draft };
export function MitigationPlan({
  data,
  area,
  recommendation,
}: {
  data: Dataset;
  area: Area;
  recommendation: string;
}) {
  const key =
    "heatwise.plan.v1." +
    JSON.stringify([data.city, data.product, area.name, area.lat, area.lon]);
  const [draft, set] = useState(empty);
  const [saved, store] = useState<Saved[]>(() => {
    try {
      const rows = JSON.parse(localStorage.getItem(key) ?? "[]");
      return Array.isArray(rows)
        ? rows.filter((x) => x?.draft?.share && x.draft.space && x.draft.rate)
        : [];
    } catch {
      return [];
    }
  });
  const [status, notify] = useState("");
  const [before, toggle] = useState(false);
  const plan = assess(draft);
  const risk = useQuery({
    queryKey: ["india-city-workspace", data.city],
    queryFn: () =>
      request<{ people_risk?: Screening }>(
        "/india/city?city=" + encodeURIComponent(data.city),
      ),
    staleTime: 180000,
    retry: false,
  });
  const grid = risk.data?.people_risk;
  const cell = grid?.cells.find(
    (c) =>
      Math.abs(c.lat - area.lat) < 0.0225 &&
      Math.abs(c.lon - area.lon) < 0.0225,
  );
  const residents = (n: number | null) =>
    n == null ? "unavailable" : Math.round(n).toLocaleString("en-IN");
  function change(update: Partial<Draft>) {
    if (update.share) toggle(false);
    set({ ...draft, checked: false, ...update });
    notify("");
  }
  function save() {
    const list = [
      { id: crypto.randomUUID(), date: new Date().toISOString(), draft },
      ...saved,
    ];
    try {
      localStorage.setItem(key, JSON.stringify(list));
      store(list);
      notify("Draft saved on this device.");
    } catch {
      notify("Browser storage unavailable. Download a copy instead.");
    }
  }
  function download() {
    const payload = {
      city: data.city,
      selection: area,
      product: data.product,
      source: data.source,
      period: data.period,
      wardSnapshot: data.ward_source,
      coveragePct: data.coverage,
      created: new Date().toISOString(),
      recommendation,
      referenceCell: cell
        ? {
            source: "Open-Meteo and WorldPop 2020",
            asOfIST: grid?.time,
            cell: cell.name,
            peakApparentC: cell.peak,
            residents: cell.pop,
            age65Plus: cell.older,
            under15: cell.children,
            scope:
              "Entire forecast cell at peak pixel. Not treated population.",
          }
        : null,
      draft,
      assessment: plan,
      status: plan.issues.length ? "Incomplete draft" : "Ready for review",
      units:
        "Eligible area in m², shares in percent, rates in INR/m², costs in INR.",
      limitations:
        "Planner inputs only. No cooling, population benefit, site permission or agency approval has been established.",
    };
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = data.city + "-mitigation.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function numeric(
    label: string,
    value: string | undefined,
    update: (v: string) => void,
  ) {
    return (
      <label>
        {label}
        <input
          type="number"
          min="0"
          step="any"
          inputMode="decimal"
          placeholder="Unknown"
          value={value ?? ""}
          onChange={(e) => update(e.target.value)}
        />
      </label>
    );
  }
  return (
    <div className="mp">
      <section className="card">
        <small>03 / DESIGN A PLAN</small>
        <h2>
          {area.name} · {area.lst.toFixed(2)} °C mean surface temperature
        </h2>
        <p>{recommendation}</p>
        <details className="mp-box" open>
          <summary>Who to consult near the hottest pixel</summary>
          {cell ? (
            <>
              <p>
                {cell.name} forecast cell · WorldPop 2020 estimated residents{" "}
                {residents(cell.pop)} · under 15 {residents(cell.children)} ·
                age 65+ {residents(cell.older)}.
              </p>
              <p>
                {cell.peak == null
                  ? "Apparent heat forecast unavailable."
                  : "Open-Meteo peak apparent temperature over 24 hours from " +
                    grid?.time +
                    " IST · " +
                    cell.peak.toFixed(1) +
                    " °C."}{" "}
                These figures cover the entire sample cell. Residents benefiting
                from this plan are unknown.
              </p>
              {grid?.asof ? (
                <p>
                  Nearby OpenStreetMap records · {grid.asof.slice(0, 10)} ·{" "}
                  {cell.sites.filter((x) => x[0] === "school").length} schools ·{" "}
                  {cell.sites.filter((x) => x[0] === "hospital").length}{" "}
                  hospitals. Verify facilities and routes locally.
                </p>
              ) : (
                <p>Facility inventory unavailable.</p>
              )}
            </>
          ) : (
            <p>
              {risk.isPending
                ? "Checking local exposure…"
                : "No matching population and forecast cell. Confirm access and outreach needs on site."}
            </p>
          )}
          <a href={"#/risk?city=" + encodeURIComponent(data.city)}>
            Review Heat Risk Intelligence
          </a>
        </details>
        <p>
          Use a field survey to identify eligible land and roofs. Exclude water,
          protected land and unsafe structures. Each square metre can be
          allocated once within its category. Slider limits are scenario
          settings, not verified capacity.
        </p>
        <div className="mp-row">
          <label>
            Plan name
            <input
              value={draft.name}
              placeholder="Pilot option"
              onChange={(e) => change({ name: e.target.value })}
            />
          </label>
          <label>
            Responsible team
            <input
              value={draft.owner}
              placeholder="Department or lead"
              onChange={(e) => change({ owner: e.target.value })}
            />
          </label>
          {numeric("Budget (₹)", draft.budget, (budget) => change({ budget }))}
        </div>
        <div className="ex-grid">
          {plan.groups.map((g) => (
            <div key={g.group} className="mp-box">
              <h3>
                {g.group} · {g.used}% allocated
              </h3>
              {numeric(
                "Eligible " + g.group.toLowerCase() + " area (m²)",
                draft.space[g.group],
                (v) => change({ space: { ...draft.space, [g.group]: v } }),
              )}
              {interventions
                .filter((i) => i.group === g.group)
                .map((i) => {
                  const share = draft.share[i.key] ?? 0,
                    item = plan.items.find((x) => x.key === i.key);
                  return (
                    <div className="mp-action" key={i.key}>
                      <label>
                        {i.label} · {share}%
                        <input
                          type="range"
                          aria-label={i.label}
                          min={0}
                          max={Math.min(i.max, 100 - g.used + share)}
                          value={share}
                          onChange={(e) =>
                            change({
                              share: {
                                ...draft.share,
                                [i.key]: Number(e.target.value),
                              },
                            })
                          }
                        />
                      </label>
                      {item && (
                        <>
                          <p>{i.check}</p>
                          {numeric(
                            i.label + " rate (₹/m²)",
                            draft.rate[i.key],
                            (v) =>
                              change({ rate: { ...draft.rate, [i.key]: v } }),
                          )}
                          <p>
                            {item.area == null
                              ? "Area unknown"
                              : item.area.toLocaleString("en-IN") + " m²"}{" "}
                            · {money(item.cost)}
                          </p>
                        </>
                      )}
                    </div>
                  );
                })}
            </div>
          ))}
        </div>
        <label>
          <input
            type="checkbox"
            checked={draft.water}
            onChange={(e) => change({ water: e.target.checked })}
          />{" "}
          Include a water-body protection survey. Record buffers and drainage
          risks before design. Survey costs are separate.
        </label>
        <p>
          <a href="https://www.epa.gov/green-infrastructure/reduce-heat-islands">
            Green infrastructure guidance
          </a>{" "}
          ·{" "}
          <a href="https://www.epa.gov/heatislands/using-cool-roofs-reduce-heat-islands">
            Cool roof guidance
          </a>{" "}
          ·{" "}
          <a href="https://www.epa.gov/heatislands/using-green-roofs-reduce-heat-islands">
            Green roof guidance
          </a>
        </p>
      </section>
      <section className="card">
        <small>04 / SCENARIO COMPARISON</small>
        <h2>Inspect the proposal</h2>
        <div className="ex-controls">
          <button aria-pressed={before} onClick={() => toggle(true)}>
            Without interventions
          </button>
          <button aria-pressed={!before} onClick={() => toggle(false)}>
            Proposed mix
          </button>
        </div>
        <p>
          Planning reference pixel at {area.lat.toFixed(5)},{" "}
          {area.lon.toFixed(5)}. Percentages guide the illustration. Building
          counts and symbol positions do not measure treated area.
        </p>
        <MitigationSimulator3D
          city={data.city}
          site={area}
          product={data.product}
          allocation={before ? {} : draft.share}
          onPreview={toggle}
          saved={draft.share}
          onMix={(share) => {
            toggle(false);
            change({ share });
          }}
        />
      </section>
      <section className="card">
        <small>05 / COST & DELIVERY</small>
        <h2 aria-live="polite">Estimated works cost · {money(plan.total)}</h2>
        <p>
          {plan.budget && plan.total != null
            ? (plan.total > plan.budget
                ? "Over budget by "
                : "Budget remaining ") +
              money(Math.abs(plan.budget - plan.total))
            : "Enter eligible areas, rates and budget to check affordability."}{" "}
          Cost equals allocated area × entered rate. Include local installation
          costs in your rates. Maintenance and surveys are excluded.
        </p>
        <ol>
          <li>
            Survey the site with residents and verify ownership, access and
            environmental restrictions.
          </li>
          <li>
            Pilot selected measures and record delivery costs and maintenance
            responsibilities.
          </li>
          <li>
            Compare matched seasonal surface temperatures and shaded pedestrian
            conditions before and after implementation, including an untreated
            comparison site.
          </li>
        </ol>
        <label>
          Schedule, constraints and monitoring notes
          <textarea
            rows={3}
            value={draft.notes}
            onChange={(e) => change({ notes: e.target.value })}
          />
        </label>
        <label>
          <input
            type="checkbox"
            checked={draft.checked}
            onChange={(e) => change({ checked: e.target.checked })}
          />{" "}
          I checked site suitability, access, non-overlapping areas and the
          selected measures’ requirements.
        </label>
        <h3>
          {plan.issues.length ? "Incomplete draft" : "Ready for human review"}
        </h3>
        {plan.issues.map((i) => (
          <div key={i}>{i}</div>
        ))}
        <div className="ex-controls">
          <button onClick={save}>Save draft</button>
          <button onClick={download}>Download plan</button>
          <button
            onClick={() => {
              set(empty());
              notify("");
              toggle(false);
            }}
          >
            New draft
          </button>
        </div>
        <p role="status">{status}</p>
        <h3>Saved options · {area.name}</h3>
        <p>
          Saved only in this browser for this site and Landsat product. Saving
          does not grant approval.
        </p>
        {saved.map((x) => {
          const a = assess(x.draft);
          return (
            <div className="mp-saved" key={x.id}>
              <b>
                {x.draft.name || "Untitled"} · {money(a.total)}
              </b>{" "}
              · {new Date(x.date).toLocaleString()} ·{" "}
              {a.issues.length ? "Incomplete" : "Ready for review"}
              <p>
                {a.items
                  .map((i) => i.label + " " + i.share + "%")
                  .join(" · ") || "No interventions"}
              </p>
              <button
                onClick={() => {
                  set(x.draft);
                  toggle(false);
                  notify("Saved option loaded.");
                }}
              >
                Load option
              </button>
            </div>
          );
        })}
      </section>
    </div>
  );
}
