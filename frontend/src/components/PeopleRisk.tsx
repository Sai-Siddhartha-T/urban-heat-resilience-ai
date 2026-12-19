import { useState } from "react";
import { MapContainer, Rectangle, TileLayer, Tooltip } from "react-leaflet";
import "./PeopleRisk.css";

type Metric = number | null;
type Cell = {
  name: string;
  lat: number;
  lon: number;
  peak: Metric;
  at: string | null;
  level: "Low" | "Moderate" | "High" | "Extreme" | null;
  pop: Metric;
  older: Metric;
  children: Metric;
  score: Metric;
  rank: Metric;
  sites: [string, string | null, string][];
};
export type Screening = { cells: Cell[]; asof: string | null; time: string };
const colors = {
  Low: "#189c87",
  Moderate: "#d9a224",
  High: "#ed671a",
  Extreme: "#bd1646",
  Unknown: "#697e93",
};
const count = (n: Metric) =>
  n === null ? "Unavailable" : Math.round(n).toLocaleString("en-IN");
const temp = (n: Metric) => (n === null ? "Unavailable" : n.toFixed(1) + " °C");
const hot = (c: Cell) => c.level === "High" || c.level === "Extreme";
const share = (n: Metric, total: Metric) =>
  n === null || !total ? "Unavailable" : ((100 * n) / total).toFixed(1) + "%";
const bounds = (c: Cell): [[number, number], [number, number]] => [
  [c.lat - 0.0225, c.lon - 0.0225],
  [c.lat + 0.0225, c.lon + 0.0225],
];
const label: Record<string, string> = {
  hospital: "Hospitals",
  clinic: "Clinics",
  school: "Schools",
  station: "Rail stations",
  bus_station: "Bus stations",
  fire_station: "Fire stations",
};
export function PeopleRisk({ data }: { data: Screening }) {
  const [selection, select] = useState("");
  const [mode, setMode] = useState("Risk rank");
  const { cells, asof, time } = data;
  const ranked = [...cells].sort((a, b) => (a.rank ?? 10) - (b.rank ?? 10));
  const heat = cells.filter(hot).sort((a, b) => b.peak! - a.peak!);
  const chosen =
    cells.find((c) => c.name === selection) ?? heat[0] ?? ranked[0];
  const peaks = cells.flatMap((c) => (c.peak === null ? [] : [c.peak]));
  const known = cells.filter((c) => c.rank !== null).length;
  const full = peaks.length === 9;
  const exposure =
    full && heat.every((c) => c.pop !== null)
      ? heat.reduce((n, c) => n + c.pop!, 0)
      : null;
  const fill = (c: Cell) =>
    mode === "Heat hazard"
      ? colors[c.level ?? "Unknown"]
      : c.rank === null
        ? colors.Unknown
        : c.rank <= 3
          ? "#7136aa"
          : c.rank <= 6
            ? "#9978cc"
            : "#beb7ec";
  const ageCells = cells.filter((c) => c.older !== null);
  const sum = (key: "pop" | "children" | "older") =>
    ageCells.reduce((v, c) => v + c[key]!, 0);
  const age = (c: Cell, key: "children" | "older") => (
    <span>
      {share(c[key], c.pop)}
      {c[key] !== null && c[key]! / c.pop! > sum(key) / sum("pop") ? (
        <b title="Above area average"> ↑</b>
      ) : null}
    </span>
  );
  return (
    <article className="card people" data-testid="heat-risk-intelligence-panel">
      <div className="pr-head">
        <h2>People at risk</h2>
        <span>Next 24 hours · {time.replace("T", " ")} IST</span>
      </div>
      <p>
        Open-Meteo apparent temperature reflects how hot the air feels.
        Satellite land surface temperature (LST) measures the ground and is
        excluded here.
      </p>
      <div className="pr-stats">
        {[
          [
            "Peak apparent heat",
            temp(peaks.length ? Math.max(...peaks) : null),
            peaks.length + " of 9 forecasts",
          ],
          [
            "High or extreme",
            heat.length + " areas",
            full ? "All areas assessed" : "Forecast incomplete",
          ],
          [
            "Residents in high heat",
            count(exposure),
            "WorldPop · 2020 estimate",
          ],
          [
            "Facilities in high heat",
            asof && full
              ? count(heat.reduce((s, c) => s + c.sites.length, 0))
              : "Unavailable",
            "OpenStreetMap records",
          ],
        ].map(([k, v, h]) => (
          <div key={k}>
            {k}
            <strong>{v}</strong>
            {h}
          </div>
        ))}
      </div>
      <p>
        <b>
          {known < 9
            ? "Incomplete age-based assessment"
            : "Age-based screening"}{" "}
          · {known}/9 areas ranked.
        </b>{" "}
        Broader vulnerability assessment incomplete. Outdoor work and cooling
        access lack verified local data.
      </p>
      <div className="pr-head">
        <h3>Risk distribution</h3>
        <div>
          {["Risk rank", "Heat hazard"].map((m) => (
            <button
              key={m}
              aria-pressed={mode === m}
              onClick={() => setMode(m)}
            >
              {m}
            </button>
          ))}
        </div>
      </div>
      <p>
        Each square represents one forecast sample about 5 km across. These
        areas can share a weather model grid point and cross municipal
        boundaries. Counts cover this grid only.
      </p>
      <div className="pr-body">
        <div>
          <MapContainer
            bounds={[bounds(cells[7])[0], bounds(cells[6])[1]]}
            scrollWheelZoom={false}
            style={{ height: 360, borderRadius: 12, zIndex: 0 }}
          >
            <TileLayer
              url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
              attribution='© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            />
            {cells.map((c) => (
              <Rectangle
                key={c.name}
                bounds={bounds(c)}
                eventHandlers={{ click: () => select(c.name) }}
                pathOptions={{
                  color: c === chosen ? "#14233e" : "white",
                  weight: c === chosen ? 4 : 1,
                  fillColor: fill(c),
                  fillOpacity: 0.64,
                }}
              >
                <Tooltip permanent direction="center" className="pr-tip">
                  {mode === "Risk rank"
                    ? c.rank
                      ? "#" + c.rank
                      : "—"
                    : (c.level ?? "—")}
                </Tooltip>
              </Rectangle>
            ))}
          </MapContainer>
          <p>
            {mode === "Risk rank"
              ? "Purple from dark to light · ranks 1–3 / 4–6 / 7–9"
              : "Green · Low   /   Gold · Moderate   /   Orange · High   /   Red · Extreme"}{" "}
            · Grey means incomplete
          </p>
        </div>
        <aside aria-live="polite">
          <h3>
            {chosen.name} · {chosen.level ?? "Forecast unavailable"}
          </h3>
          <strong>{temp(chosen.peak)}</strong> {chosen.at?.replace("T", " ")}{" "}
          {chosen.at && "IST"}
          <p>
            {count(chosen.pop)} residents
            <br />
            Under 15 · {count(chosen.children)} ({age(chosen, "children")})
            <br />
            Age 65+ · {count(chosen.older)} ({age(chosen, "older")})
          </p>
          <h4>Response priorities</h4>
          <p>
            {!chosen.level
              ? "Check local forecasts before assigning resources."
              : chosen.level === "Extreme"
                ? "Review emergency response readiness, cooling centre capacity and urgent outreach with local authorities."
                : chosen.level === "High"
                  ? "Review local heat alerts, prepare cooling centres and coordinate outreach to older residents and schools."
                  : chosen.level === "Moderate"
                    ? "Monitor forecasts and confirm cooling locations and outreach contacts."
                    : "Maintain routine monitoring."}
          </p>
          <b>{hot(chosen) ? "Facilities in high heat" : "Mapped facilities"}</b>
          {!asof ? (
            <p>Facility inventory unavailable.</p>
          ) : !chosen.sites.length ? (
            <p>No matching records. Coverage may be incomplete.</p>
          ) : (
            Object.entries(label).map(([k, l]) => {
              const group = chosen.sites.filter((s) => s[0] === k);
              return group.length ? (
                <details key={k}>
                  <summary>
                    {l} · {group.length}
                  </summary>
                  {group.map(([, name, id]) => (
                    <div key={id}>
                      <a
                        href={"https://www.openstreetmap.org/" + id}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {name || id}
                      </a>
                    </div>
                  ))}
                </details>
              ) : null;
            })
          )}
        </aside>
      </div>
      <p>
        <b>Heat watch · </b>
        {heat.length
          ? heat.map((c) => (
              <button key={c.name} onClick={() => select(c.name)}>
                {c.name} · {c.level}
              </button>
            ))
          : full
            ? "No areas reach High."
            : "No High readings in available forecasts. Coverage incomplete."}{" "}
        Planning screen only. Check{" "}
        <a href="https://mausam.imd.gov.in/">IMD warnings</a> before acting.
      </p>
      <div style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              {[
                "Rank",
                "Area",
                "Hazard",
                "Peak",
                "Residents",
                "Under 15",
                "65+",
                "Score / 100",
              ].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ranked.map((c) => (
              <tr key={c.name} className={c === chosen ? "pr-picked" : ""}>
                <td>{c.rank ?? "—"}</td>
                <td>
                  <button onClick={() => select(c.name)}>{c.name}</button>
                </td>
                <td>
                  <i style={{ background: colors[c.level ?? "Unknown"] }} />
                  {c.level ?? "Unknown"}
                </td>
                <td>{temp(c.peak)}</td>
                <td>{count(c.pop)}</td>
                <td>{age(c, "children")}</td>
                <td>{age(c, "older")}</td>
                <td>{c.score?.toFixed(1) ?? "Incomplete"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        ↑ Above the population-weighted share across areas with age data. Tied
        scores share a rank.
      </p>
      <details>
        <summary>Scoring, coverage and sources</summary>
        <p>
          Local screening bands for peak{" "}
          <a href="https://open-meteo.com/en/docs">Open-Meteo</a> apparent
          temperature in the next 24 hourly forecasts. Low below 26 °C, Moderate
          from 26, High from 32 and Extreme from 41. These are planning
          thresholds only, without clinical or IMD validation.
        </p>
        <p>
          Relative score = 100 × hazard × √(exposure × vulnerability). Hazard
          rises linearly from 0 at 20 °C to 1 at 45 °C, capped at both ends.
          Exposure is residents divided by the largest available area
          population. Vulnerability is the fraction under 15 or aged 65+.
          Compare within this grid only. Missing inputs prevent scoring.
        </p>
        <p>
          <a href="https://developers.google.com/earth-engine/datasets/catalog/WorldPop_GP_100m_pop_age_sex_cons_unadj">
            WorldPop 2020 · CC BY 4.0
          </a>{" "}
          modelled residential counts summed by valid pixel centres. No daytime
          movement or individual exposure is measured.{" "}
          <a href="https://www.openstreetmap.org/copyright">
            © OpenStreetMap contributors · ODbL
          </a>{" "}
          {asof?.slice(0, 10)}. Points and feature centres may omit or duplicate
          facilities.
        </p>
      </details>
    </article>
  );
}
