import { MitigationPlan } from "./simulation/MitigationPlan";
import { useEffect, useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import {
  MapContainer,
  ImageOverlay,
  CircleMarker,
  Tooltip,
  useMapEvents,
} from "react-leaflet";
import { request } from "../services/apiClient";
import "./ExplainEvidence.css";

type RefArea = { name: string; coords?: [number, number] };
export type Area = {
  name: string;
  lst: number;
  count: number;
  total: number;
  lat: number;
  lon: number;
  maximum: number;
  ndvi?: number;
  ndbi?: number;
};
export type Dataset = {
  city: string;
  product: string;
  source: string;
  ward_source?: string;
  period: string[];
  latest?: string;
  scenes: number;
  coverage: number;
  areas: Area[];
  overlay: number[];
  stops: [number, string][];
  median: number;
  mean: number;
  drivers: { key: string; r: number | null; n: number }[];
};
type Model = {
  version: string;
  dataset: string;
  window: string;
  forecast: number;
  baseline: number;
  mae: number;
  p90: number;
  test: number;
  train: number;
  shap: Record<string, number>;
};
type Response = {
  first: Area;
  second: Area;
  drivers: string;
  compare: string;
  optimizer: string;
  answer: string;
  agent: string;
};
function Pick({
  onPick,
  bounds,
}: {
  bounds: number[];
  onPick: (coords: [number, number]) => void;
}) {
  const map = useMapEvents({
    click(e) {
      onPick([e.latlng.lat, e.latlng.lng]);
    },
  });
  useEffect(() => {
    const [w, s, e, n] = bounds;
    const observer = new ResizeObserver(() => {
      map.invalidateSize({ animate: false });
      map.fitBounds(
        [
          [s, w],
          [n, e],
        ],
        { animate: false, padding: [8, 8] },
      );
    });
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map, bounds]);
  return null;
}
export function ExplainEvidence({
  city,
  planning = false,
}: {
  city: string;
  planning?: boolean;
}) {
  const query = useQuery({
    queryKey: ["explanation", city],
    queryFn: () =>
      request<Dataset>("/india/explain?city=" + encodeURIComponent(city)),
    retry: false,
  });
  if (!query.data)
    return (
      <p role="status">
        {query.error
          ? "No verified Landsat analysis available. " + query.error.message
          : "Reading the local Landsat observations…"}
      </p>
    );
  return (
    <Workspace planning={planning} key={query.data.product} data={query.data} />
  );
}
function Workspace({
  data: d,
  planning,
}: {
  data: Dataset;
  planning: boolean;
}) {
  const { city, product, areas } = d;
  const [first, setFirst] = useState<RefArea>({
    name: (areas.find((a) => a.name === "Hotspot 1") ?? areas[0]).name,
  });
  const [second, setSecond] = useState<RefArea>({
    name: (areas.find((a) => a.name === "Centre") ?? areas[1] ?? areas[0]).name,
  });
  const [target, setTarget] = useState("A");
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<{ q: string; r: Response }[]>([]);
  const payload = { city, product, first, second };
  const query = useQuery({
    queryKey: ["selection", payload],
    queryFn: () => request<Response>("/india/explain", payload),
    retry: false,
  });
  // Keep the active draft mounted even if comparison B changes or has no pixels.
  const site = useQuery({
    queryKey: ["planning-site", city, product, first],
    enabled: planning,
    queryFn: () =>
      request<Response>("/india/explain", {
        city,
        product,
        first,
        second: first,
      }),
    staleTime: 300000,
    retry: false,
  });
  const model = useQuery({
    queryKey: ["explanation-model", city, product],
    enabled: !planning,
    queryFn: () =>
      request<{ model: Model | null }>(
        "/india/explain/model?city=" +
          encodeURIComponent(city) +
          "&product=" +
          product,
      ),
    retry: false,
  });
  const chat = useMutation({
    mutationFn: (q: string) =>
      request<Response>("/india/explain", { ...payload, question: q }),
    onSuccess: (r, q) => {
      setHistory((prev) => [{ q, r }, ...prev]);
      setQuestion("");
    },
  });
  const m = model.data?.model;
  const r = query.data;
  const [w, s, e, n] = d.overlay;
  const date = d.period?.join(" to ") ?? "Period unavailable";
  const source = city + " · " + date + " · Landsat " + product.slice(0, 10);
  return (
    <div
      className="explain-evidence"
      data-testid={planning ? "mitigation-planning" : "ai-explanations-hub"}
    >
      <div className="ex-grid">
        <section className="card">
          <small>01 / OBSERVED SURFACE HEAT</small>
          <h2>
            {planning ? "Choose a planning site in" : "Explore"} {city}
          </h2>
          {planning && (
            <p>
              Plan for A. Use B to compare conditions. Changing A starts a new
              draft. Save any work you want to keep first.
            </p>
          )}
          <p>
            Choose two study sectors or hotspots, or click the Landsat map to
            inspect a pixel. Sectors divide the raster into thirds and may cross
            neighbourhood boundaries.
          </p>
          {d.ward_source && (
            <p>
              <a href={d.ward_source}>Ward snapshot</a> · Only the part of each
              ward with observed pixels is included. Current boundaries are
              unconfirmed.
            </p>
          )}
          <div className="ex-picks">
            {[first, second].map((ref, i) => (
              <label key={i}>
                Location {i ? "B" : "A"}
                <select
                  aria-label={"Location " + (i ? "B" : "A")}
                  value={ref.name}
                  onChange={(e) =>
                    (i ? setSecond : setFirst)({ name: e.target.value })
                  }
                >
                  {ref.coords && <option value="">Map point</option>}
                  {areas.map((a) => (
                    <option key={a.name} value={a.name}>
                      {a.name} · {a.lst.toFixed(1)} °C
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <div className="ex-controls">
            Map click sets{" "}
            {["A", "B"].map((k) => (
              <button
                key={k}
                aria-pressed={k === target}
                onClick={() => setTarget(k)}
              >
                {k}
              </button>
            ))}
          </div>
          <MapContainer
            bounds={[
              [s, w],
              [n, e],
            ]}
            zoomSnap={0.25}
            scrollWheelZoom={false}
            style={{
              height: 320,
              background: "#0b2032",
              borderRadius: 12,
              zIndex: 0,
            }}
          >
            <ImageOverlay
              url={
                "/api/india/city/raster.png?city=" +
                encodeURIComponent(city) +
                "&product=" +
                product
              }
              bounds={[
                [s, w],
                [n, e],
              ]}
            />
            <Pick
              bounds={d.overlay}
              onPick={(coords) =>
                (target === "A" ? setFirst : setSecond)({ name: "", coords })
              }
            />
            {r &&
              [r.first, r.second].map((a, i) => (
                <CircleMarker
                  key={i}
                  center={[a.lat, a.lon]}
                  radius={7}
                  pathOptions={{
                    color: "white",
                    fillOpacity: 1,
                    fillColor: i ? "#06675f" : "#823c92",
                  }}
                >
                  <Tooltip permanent direction={i ? "bottom" : "top"}>
                    {i ? "B" : "A"} · {a.maximum.toFixed(1)} °C
                  </Tooltip>
                </CircleMarker>
              ))}
          </MapContainer>
          {d.stops && (
            <div
              aria-label="Surface temperature scale in Celsius"
              style={{ display: "flex", marginTop: 10 }}
            >
              {d.stops.map(([t, color]) => (
                <span
                  style={{
                    flex: 1,
                    textAlign: "center",
                    borderTop: "7px solid " + color,
                    fontSize: 12,
                  }}
                  key={t}
                >
                  {t}°
                </span>
              ))}
            </div>
          )}
          <p>
            Markers show each selection’s hottest pixel. Hotspots start at{" "}
            {(d.median + 2).toFixed(2)} °C, two degrees above the study median.
            Dark background indicates missing coverage.
          </p>
        </section>
        <section className="card">
          <small>02 / LOCAL EVIDENCE</small>
          <h2>{planning ? "Site assessment" : "Why is this area hot?"}</h2>
          {query.error ? (
            <p role="alert">{query.error.message} Choose a valid location.</p>
          ) : !r ? (
            <p>Checking pixels…</p>
          ) : (
            <>
              <p>{r.drivers}</p>
              <table>
                <thead>
                  <tr>
                    <th>Indicator</th>
                    <th>A</th>
                    <th>B</th>
                  </tr>
                </thead>
                <tbody>
                  {(["lst", "ndvi", "ndbi", "count"] as const).map((key, i) => (
                    <tr key={key}>
                      <td>
                        {
                          [
                            "Mean surface °C",
                            "Vegetation · NDVI",
                            "Built-up proxy · NDBI",
                            "Valid LST pixels",
                          ][i]
                        }
                      </td>
                      {[r.first, r.second].map((a, j) => (
                        <td key={j}>
                          {a[key]?.toFixed(i === 3 ? 0 : i === 0 ? 2 : 3) ??
                            "Missing"}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p>
                Pixels with usable temperatures · A{" "}
                {r.first.count.toLocaleString()} of{" "}
                {r.first.total.toLocaleString()} · B{" "}
                {r.second.count.toLocaleString()} of{" "}
                {r.second.total.toLocaleString()}. Counts cover the study
                overlap only.
              </p>
              <h3>How the areas differ</h3>
              <p>{r.compare}</p>
              <p>
                NDVI tracks greenness. NDBI can reflect buildings or bare
                ground. A positive correlation (r) means higher values coincide
                with warmer surfaces. Neither index measures land-cover
                percentage.
              </p>
            </>
          )}
        </section>
      </div>
      {planning ? (
        site.data ? (
          <MitigationPlan
            key={JSON.stringify(first)}
            data={d}
            area={site.data.first}
            recommendation={site.data.optimizer}
          />
        ) : (
          <p role="status">Select a valid site to plan.</p>
        )
      ) : (
        <>
          {" "}
          <section className="card">
            <small>03 / ASK ABOUT THESE RESULTS</small>
            <h2>Ask Heatwise AI</h2>
            <p>
              Answers use local evidence and the current selections. For a named
              street or neighbourhood, choose its ward where available or locate
              it on the map. Latest reply first.
            </p>
            <div role="log" key={history.length}>
              {history.map(({ q, r }, i) => (
                <div className="ex-turn" key={i}>
                  <b>{q}</b>
                  <p>{r.answer}</p>
                  <small>
                    {r.agent} · {r.first.name} / {r.second.name} · {source}
                  </small>
                </div>
              ))}
            </div>
            <div className="ex-controls">
              {[
                "Why is this area hot?",
                "Compare these areas",
                "Who is exposed?",
                "What can we do?",
                "Explain SHAP",
              ].map((q) => (
                <button
                  key={q}
                  disabled={!r || chat.isPending}
                  onClick={() => chat.mutate(q)}
                >
                  {q}
                </button>
              ))}
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (question.trim() && r && !chat.isPending)
                  chat.mutate(question.trim());
              }}
            >
              <input
                id="ai-explain-question"
                aria-label="Ask Heatwise AI"
                placeholder="Why is the north hotter than the south?"
                maxLength={500}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
              />
              <button disabled={!r || chat.isPending || !question.trim()}>
                {chat.isPending ? "Checking…" : "Ask"}
              </button>
            </form>
            {chat.error && <p role="alert">{chat.error.message}</p>}
          </section>
          <div className="ex-grid">
            <section className="card">
              <small>04 / ACTIONS FOR A</small>
              <h2>What could help?</h2>
              <p>{r?.optimizer ?? "Choose a valid area to review options."}</p>
              <p>
                These are options to investigate. Local cooling has not been
                measured.
              </p>
              <a href="https://www.epa.gov/green-infrastructure/reduce-heat-islands">
                EPA · vegetation
              </a>{" "}
              ·{" "}
              <a href="https://www.epa.gov/heatislands/using-cool-roofs-reduce-heat-islands">
                Cool roofs
              </a>{" "}
              ·{" "}
              <a href="https://www.epa.gov/heatislands/using-green-roofs-reduce-heat-islands">
                Green roofs
              </a>{" "}
              ·{" "}
              <a href="https://www.sciencedirect.com/science/article/pii/S1618866724003261">
                Blue space review
              </a>
            </section>
            <section className="card">
              <small>05 / MODEL EVIDENCE</small>
              <h2>What influenced the prediction?</h2>
              {m ? (
                <>
                  <p>
                    Random forest · {m.window} 2027 study mean prediction{" "}
                    <b>{m.forecast.toFixed(2)} °C</b>. This is a seasonal
                    estimate across the study footprint.
                  </p>
                  {Object.entries(m.shap)
                    .sort((a, b) => b[1] - a[1])
                    .map(([k, v]) => (
                      <div key={k}>
                        {k} · {v.toFixed(3)} °C
                        <meter
                          aria-label={k}
                          value={v}
                          max={Math.max(...Object.values(m.shap), 0.001)}
                        />
                      </div>
                    ))}
                  <p>
                    Mean absolute TreeSHAP contribution on every fifth test
                    pixel. Larger values indicate more influence on predictions.
                    They show neither direction nor causation.
                  </p>
                  <p>
                    Trained on {m.train} western pixel pairs from 2021–25. On{" "}
                    {m.test} eastern pixels held out for 2026, mean absolute
                    error was {m.mae.toFixed(2)} °C versus{" "}
                    {m.baseline.toFixed(2)} °C repeating 2025. One test season
                    limits confidence.
                  </p>
                  <small>
                    {m.version} · input {m.dataset.slice(0, 12)}
                  </small>
                </>
              ) : (
                <p>
                  {model.isPending
                    ? "Checking held-out performance…"
                    : model.error
                      ? "Model check failed. SHAP withheld."
                      : "No qualifying seasonal model for this footprint. Predictions and SHAP are unavailable."}
                </p>
              )}
            </section>
          </div>
        </>
      )}
      <section className="card">
        <small>EVIDENCE & CONFIDENCE</small>
        <h2>{d.source}</h2>
        <p>
          {date} · {d.scenes ?? "Unknown"} scenes · latest valid acquisition{" "}
          {d.latest?.slice(0, 10) ?? "unavailable"} · {d.coverage.toFixed(1)}%
          valid study coverage
        </p>
        <p>
          Confidence in cause is low. Satellite composites measure historical
          surface heat, not current air temperature. Cloud gaps, mixed surfaces
          and surrounding land use can affect the results. A single pixel is
          especially sensitive to location.
        </p>
        {d.drivers.map((x) => (
          <p key={x.key}>
            {x.key.toUpperCase()} · r {x.r?.toFixed(3) ?? "unavailable"} across{" "}
            {x.n.toLocaleString()} paired pixels
          </p>
        ))}
        <small>Product {product} · Local LangGraph evidence routing v1</small>
      </section>
    </div>
  );
}
