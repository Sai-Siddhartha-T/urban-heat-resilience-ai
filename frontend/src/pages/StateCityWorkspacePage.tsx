import React, { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { request } from "../services/apiClient";
import { MitigationSimulator3D } from "../components/simulation/MitigationSimulator3D";
import { ThermalIntelligenceMap } from "../components/map/ThermalIntelligenceMap";
import { NightGlobeShowcase } from "../components/background/NightGlobeShowcase";

interface SectorPoint {
  id: string;
  name: string;
  lat: number;
  lon: number;
  temperature_2m_c: number | null;
  apparent_temperature_c: number | null;
  relative_humidity_pct: number | null;
  wind_speed_kmh: number | null;
  shortwave_radiation_wm2: number | null;
  heat_stress: string;
  observation_time: string | null;
  is_hotspot: boolean;
}

interface AirQualityStation {
  id: number | null;
  name: string;
  locality?: string | null;
  distance_m?: number | null;
  parameters: string[];
}

interface IndiaCityWorkspace {
  city: string;
  state: string;
  zone: string;
  climate: string;
  deep_city: string | null;
  center: { lat: number; lon: number };
  satellite_monitoring: {
    status: string;
    source: string;
    earth_engine_configured?: boolean;
    note: string;
  };
  air_quality?: {
    status: string;
    source?: string;
    reason?: string;
    stations: AirQualityStation[];
  };
  realtime_map: {
    source: string;
    weather_error: string | null;
    core: SectorPoint;
    sectors: SectorPoint[];
  };
  heat_prediction: {
    kind: string;
    source: string;
    hourly_24h: { time: string; temperature_2m_c: number | null; apparent_temperature_c: number | null }[];
    daily_5d: { date: string; temp_max_c: number | null; temp_min_c: number | null; apparent_max_c: number | null }[];
  };
  environmental_drivers: {
    climate_zone: string;
    drivers: string[];
    indicators: string[];
  };
  heat_risk: {
    methodology: string;
    hazard_level: string;
    apparent_temperature_c: number | null;
    limitations: string[];
  };
  geospatial_optimization: {
    solver_framework: string;
    recommendations: {
      rank: number;
      intervention: string;
      target_sector: string;
      constraints: string;
      estimated_cooling_c: string;
    }[];
  };
  mitigations: string[];
  retrieved_at: string;
}

interface RagResponse {
  city: string;
  state: string;
  question: string;
  answer: string;
  provider?: string;
  sources: { id: string; title: string; snippet: string }[];
  grounded: boolean;
  retrieved_at: string;
}

const MODULE_TITLES: Record<string, string> = {
  overview: "City Command Center",
  map: "Thermal Intelligence Map",
  prediction: "Heat Analytics & Prediction",
  heat: "Heat Analytics & Prediction",
  environmental: "Environmental Driver Analysis",
  risk: "Heat Risk Intelligence",
  explain: "AI Explanations",
  simulator: "3D Mitigation Planning",
  optimizer: "Intervention Optimization",
  assistant: "AI Operations Center (RAG)",
  reports: "Evidence-Backed City Report",
  compare: "5-Day Thermal Comparison",
};

export const StateCityWorkspacePage: React.FC<{ city: string; page?: string }> = ({
  city,
  page = "overview",
}) => {
  const [question, setQuestion] = useState(
    `Why is ${city} experiencing overheating and what mitigation plan is most effective?`,
  );
  const [approvedPlan, setApprovedPlan] = useState(false);

  const wsQuery = useQuery({
    queryKey: ["india-city-workspace", city],
    queryFn: () => request<IndiaCityWorkspace>(`/india/city?city=${encodeURIComponent(city)}`),
    staleTime: 180_000,
  });

  const thermalSummaryQuery = useQuery({
    queryKey: ["india-raster", city, ""],
    queryFn: () =>
      request<{
        landsat: null | {
          available: boolean;
          total_hotspot_count: number;
          hotspot_threshold_c: number;
        };
      }>(`/india/city/observations?city=${encodeURIComponent(city)}`),
    staleTime: 120_000,
  });

  const rag = useMutation({
    mutationFn: (q: string) => request<RagResponse>("/india/city/ask", { city, question: q }),
  });

  const ingest = useMutation({
    onSuccess: () => { void thermalSummaryQuery.refetch(); void wsQuery.refetch(); },
    mutationFn: () =>
      request<{
        city: string;
        status: string;
        product_id?: string;
        scene_count?: number;
        latest_valid_acquisition?: string;
        statistics?: { mean?: number; min?: number; max?: number };
      }>(`/india/city/ingest?city=${encodeURIComponent(city)}`, {}),
  });

  const ws = wsQuery.data;

  const hotspotSectors = useMemo(
    () => (ws?.realtime_map.sectors ?? []).filter((s) => s.is_hotspot),
    [ws],
  );

  const driverWeights = useMemo(() => {
    if (!ws) return [];
    const baseHum = ws.realtime_map.core.relative_humidity_pct ?? 50;
    const baseRad = ws.realtime_map.core.shortwave_radiation_wm2 ?? 150;
    return ws.environmental_drivers.drivers.map((d, idx) => ({
      driver: d.length > 34 ? `${d.slice(0, 34)}…` : d,
      fullDriver: d,
      associationScore: Math.max(25, Math.round(85 - idx * 14 + (baseHum > 65 ? 8 : 0) + (baseRad > 300 ? 6 : 0))),
    }));
  }, [ws]);

  const markdownReport = useMemo(() => {
    if (!ws) return "";
    const core = ws.realtime_map.core;
    return [
      `# Heatwise Urban Heat Resilience Report — ${ws.city}, ${ws.state}`,
      `Generated: ${ws.retrieved_at}`,
      `Zone: ${ws.zone} India · Climate: ${ws.climate}`,
      "",
      "## 1. Live Atmospheric Conditions (Open-Meteo)",
      `- 2m Air Temperature: ${core.temperature_2m_c ?? "N/A"} °C`,
      `- Apparent Temperature: ${core.apparent_temperature_c ?? "N/A"} °C`,
      `- Relative Humidity: ${core.relative_humidity_pct ?? "N/A"}%`,
      `- Heat Stress Screening: ${ws.heat_risk.hazard_level}`,
      "",
      `## 2. Overheating Sectors in ${ws.city} (${hotspotSectors.length} detected)`,
      ...hotspotSectors.map(
        (h) => `- ${h.name} (${h.lat}, ${h.lon}): Air ${h.temperature_2m_c ?? "N/A"} °C, Apparent ${h.apparent_temperature_c ?? "N/A"} °C`,
      ),
      "",
      "## 3. Environmental Drivers",
      ...ws.environmental_drivers.drivers.map((d) => `- ${d}`),
      "",
      "## 4. Physical-Constraint Optimization Plan (No Financial Budget Cap)",
      ...ws.geospatial_optimization.recommendations.map(
        (r) => `- Rank #${r.rank}: ${r.intervention} at ${r.target_sector} (${r.estimated_cooling_c}) — ${r.constraints}`,
      ),
    ].join("\n");
  }, [ws, hotspotSectors]);

  const downloadJson = () => {
    if (!ws) return;
    const blob = new Blob([JSON.stringify(ws, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `heatwise-${ws.city.toLowerCase()}-report.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const downloadMarkdown = () => {
    if (!ws) return;
    const blob = new Blob([markdownReport], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `heatwise-${ws.city.toLowerCase()}-report.md`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const activeTitle = MODULE_TITLES[page] || "City Command Center";

  return (
    <section className="observed-analysis" data-testid="state-city-workspace">
      <header>
        <p className="muted">
          {ws ? `${ws.state} · ${ws.zone} India · ${ws.climate} · Module: ${activeTitle}` : "Pan-India City Intelligence"}
        </p>
        <h1>{city} · {activeTitle}</h1>
        <p>
          Dedicated {city} thermal intelligence using live Open-Meteo telemetry, OpenAQ v3 air quality, and Google Earth Engine Landsat 8/9 support.
        </p>
      </header>

      {(page === "map" || page === "overview") && <ThermalIntelligenceMap key={city} city={city} />}
      {wsQuery.isLoading && <p role="status">Loading live telemetry &amp; geospatial intelligence for {city}…</p>}
      {wsQuery.isError && <p role="alert">Unable to load city workspace: {wsQuery.error.message}</p>}

      {ws && (
        <>
          <NightGlobeShowcase city={ws.city} />
          <div className="observation-metrics">
            <article className="card" style={{ borderTop: "2px solid #7FA3B8" }}>
              <p className="muted" style={{ textTransform: "uppercase", letterSpacing: "0.06em", fontSize: 11 }}>
                Live 2m Air Temperature
              </p>
              <strong style={{ fontSize: 24, display: "block", marginTop: 4 }}>
                {ws.realtime_map.core.temperature_2m_c != null
                  ? `${ws.realtime_map.core.temperature_2m_c.toFixed(1)} °C`
                  : "Unavailable"}
              </strong>
              <span className="muted" style={{ fontSize: 11 }}>Open-Meteo live station grid</span>
            </article>
            <article className="card" style={{ borderTop: "2px solid #C76B3D" }}>
              <p className="muted" style={{ textTransform: "uppercase", letterSpacing: "0.06em", fontSize: 11 }}>
                Apparent Temperature
              </p>
              <strong style={{ fontSize: 24, display: "block", marginTop: 4 }}>
                {ws.realtime_map.core.apparent_temperature_c != null
                  ? `${ws.realtime_map.core.apparent_temperature_c.toFixed(1)} °C`
                  : "Unavailable"}
              </strong>
              <span className="muted" style={{ fontSize: 11 }}>Humidity {ws.realtime_map.core.relative_humidity_pct ?? "N/A"}% · Wind {ws.realtime_map.core.wind_speed_kmh ?? "N/A"} km/h</span>
            </article>
            <article className="card" style={{ borderTop: "2px solid #eab308" }}>
              <p className="muted" style={{ textTransform: "uppercase", letterSpacing: "0.06em", fontSize: 11 }}>
                Heat Stress Screening
              </p>
              <strong style={{ fontSize: 24, display: "block", marginTop: 4 }}>{ws.heat_risk.hazard_level}</strong>
              <span className="muted" style={{ fontSize: 11 }}>Atmospheric thermal hazard</span>
            </article>
            <article className="card" style={{ borderTop: "2px solid #A83232" }}>
              <p className="muted" style={{ textTransform: "uppercase", letterSpacing: "0.06em", fontSize: 11 }}>
                {ws.city} Satellite Hotspots
              </p>
              <strong style={{ fontSize: 24, display: "block", marginTop: 4 }}>
                {thermalSummaryQuery.data?.landsat?.available
                  ? `${thermalSummaryQuery.data.landsat.total_hotspot_count} regions`
                  : "0 (GEE pending)"}
              </strong>
              <span className="muted" style={{ fontSize: 11 }}>
                {thermalSummaryQuery.data?.landsat?.available
                  ? `≥ ${thermalSummaryQuery.data.landsat.hotspot_threshold_c.toFixed(1)} °C · 30m Landsat`
                  : `${hotspotSectors.length}/${ws.realtime_map.sectors.length} warm atmospheric sectors`}
              </span>
            </article>
          </div>

          {/* Executive Key Insights Brief */}
          <article
            className="card"
            data-testid="executive-insights-panel"
            style={{
              background: "linear-gradient(135deg, rgba(21,29,38,0.92) 0%, rgba(16,21,28,0.96) 100%)",
              border: "1px solid rgba(199, 107, 61, 0.35)",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
              <h2 style={{ margin: 0 }}>Key Urban Heat Insights · {ws.city}</h2>
              <span
                style={{
                  fontSize: 11,
                  padding: "3px 8px",
                  borderRadius: 999,
                  background: "rgba(161, 174, 141, 0.16)",
                  color: "#A1AE8D",
                  border: "1px solid rgba(161, 174, 141, 0.35)",
                }}
              >
                Actionable Decision Brief
              </span>
            </div>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
                gap: 12,
                marginTop: 12,
              }}
            >
              <div style={{ padding: 12, background: "#10151C", borderRadius: 8, borderLeft: "3px solid #A83232" }}>
                <p className="muted" style={{ fontSize: 11, textTransform: "uppercase", margin: 0 }}>1. Where It Is Hottest</p>
                <strong style={{ display: "block", marginTop: 4 }}>
                  {hotspotSectors.length > 0
                    ? hotspotSectors.map((h) => h.name).join(", ")
                    : `${ws.city} Core`}
                </strong>
                <p className="muted" style={{ fontSize: 12, marginTop: 4, marginBottom: 0 }}>
                  {hotspotSectors.length > 0
                    ? `Peak sector apparent temp ${Math.max(...hotspotSectors.map((h) => h.apparent_temperature_c ?? 0)).toFixed(1)} °C across ${hotspotSectors.length} detected heating spots.`
                    : "No sector currently exceeds the city mean threshold."}
                </p>
              </div>

              <div style={{ padding: 12, background: "#10151C", borderRadius: 8, borderLeft: "3px solid #C76B3D" }}>
                <p className="muted" style={{ fontSize: 11, textTransform: "uppercase", margin: 0 }}>2. Why It Is Happening</p>
                <strong style={{ display: "block", marginTop: 4 }}>
                  {ws.environmental_drivers.drivers[0] || ws.climate}
                </strong>
                <p className="muted" style={{ fontSize: 12, marginTop: 4, marginBottom: 0 }}>
                  {ws.air_quality?.stations?.length
                    ? `${ws.air_quality.stations.length} OpenAQ v3 stations active nearby.`
                    : "Atmospheric humidity & surface built-up heat retention."}
                </p>
              </div>

              <div style={{ padding: 12, background: "#10151C", borderRadius: 8, borderLeft: "3px solid #eab308" }}>
                <p className="muted" style={{ fontSize: 11, textTransform: "uppercase", margin: 0 }}>3. Exposure &amp; Risk</p>
                <strong style={{ display: "block", marginTop: 4 }}>
                  {ws.heat_risk.hazard_level} Heat-Stress Screening
                </strong>
                <p className="muted" style={{ fontSize: 12, marginTop: 4, marginBottom: 0 }}>
                  {ws.deep_city
                    ? "Full WorldPop 2020 demographic exposure & ward study available below."
                    : "Atmospheric hazard screened; municipal census/ward vulnerability layer pending."}
                </p>
              </div>

              <div style={{ padding: 12, background: "#10151C", borderRadius: 8, borderLeft: "3px solid #A1AE8D" }}>
                <p className="muted" style={{ fontSize: 11, textTransform: "uppercase", margin: 0 }}>4. Priority Action</p>
                <strong style={{ display: "block", marginTop: 4 }}>
                  {ws.geospatial_optimization.recommendations[0]?.intervention || "Cool roofs & urban canopy"}
                </strong>
                <p className="muted" style={{ fontSize: 12, marginTop: 4, marginBottom: 0 }}>
                  Target: {ws.geospatial_optimization.recommendations[0]?.target_sector || ws.city} · Est.{" "}
                  {ws.geospatial_optimization.recommendations[0]?.estimated_cooling_c || "0.8–1.9 °C"}.
                </p>
              </div>
            </div>
          </article>



          {(page === "overview" || page === "map" || page === "environmental") && (
            <article className="card">
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "center" }}>
                <div>
                  <h2>Satellite Monitoring (GEE) &amp; Live Air Quality (OpenAQ v3)</h2>
                  <p className="muted">{ws.satellite_monitoring.note}</p>
                </div>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button type="button" onClick={() => ingest.mutate()} disabled={ingest.isPending}>
                    {ingest.isPending ? "Ingesting Landsat 8/9 (GEE)…" : "Acquire Live Landsat 8/9 (GEE)"}
                  </button>
                  <button type="button" onClick={downloadJson}>Download JSON</button>
                </div>
              </div>
              {ingest.isError && <p role="alert" style={{ marginTop: 8 }}>Landsat GEE ingestion error: {ingest.error.message}</p>}
              {ingest.data && (
                <p style={{ marginTop: 8, color: "#A1AE8D" }}>
                  Ingested Landsat 8/9 product <strong>{ingest.data.product_id?.slice(0, 12)}</strong> ·{" "}
                  Mean LST: <strong>{ingest.data.statistics?.mean?.toFixed(2) ?? "N/A"} °C</strong> ·{" "}
                  Scenes: {ingest.data.scene_count ?? "N/A"}
                </p>
              )}
              {ws.air_quality && (
                <div style={{ marginTop: 10 }}>
                  <strong>OpenAQ v3 Stations within 25 km of {ws.city} ({ws.air_quality.stations.length}):</strong>{" "}
                  {ws.air_quality.stations.length > 0 ? (
                    <span className="muted">
                      {ws.air_quality.stations.map((st) => `${st.name} (${st.parameters.join(", ") || "active"})`).join(" · ")}
                    </span>
                  ) : (
                    <span className="muted">{ws.air_quality.reason || "No OpenAQ v3 stations within 25 km."}</span>
                  )}
                </div>
              )}
            </article>
          )}

          {(page === "overview" || page === "prediction" || page === "heat" || page === "compare") && (
            <article className="card">
              <h2>{ws.city} · Heat Detection, 24-Hour Forecast &amp; 5-Day Outlook</h2>
              <p className="muted">{ws.heat_prediction.source} (Atmospheric forecast — distinct from 30m satellite LST).</p>
              <div style={{ height: 240, marginTop: 10 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={ws.heat_prediction.hourly_24h}>
                    <CartesianGrid stroke="rgba(146,155,166,0.16)" strokeDasharray="3 3" />
                    <XAxis dataKey="time" tickFormatter={(v) => String(v).slice(11, 16)} stroke="#929BA6" fontSize={11} />
                    <YAxis stroke="#929BA6" fontSize={11} unit="°C" />
                    <Tooltip contentStyle={{ background: "#10151C", border: "1px solid #202A34", color: "#FCF4EA" }} />
                    <Area type="monotone" dataKey="apparent_temperature_c" name="Apparent °C" stroke="#C76B3D" fill="rgba(199,107,61,0.22)" />
                    <Area type="monotone" dataKey="temperature_2m_c" name="2m Air °C" stroke="#A1AE8D" fill="rgba(161,174,141,0.14)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
              <div className="observation-table" style={{ marginTop: 12 }}>
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Max Air °C</th>
                      <th>Min Air °C</th>
                      <th>Max Apparent °C</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ws.heat_prediction.daily_5d.map((d) => (
                      <tr key={d.date}>
                        <td>{d.date}</td>
                        <td>{d.temp_max_c != null ? `${d.temp_max_c.toFixed(1)} °C` : "N/A"}</td>
                        <td>{d.temp_min_c != null ? `${d.temp_min_c.toFixed(1)} °C` : "N/A"}</td>
                        <td>{d.apparent_max_c != null ? `${d.apparent_max_c.toFixed(1)} °C` : "N/A"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </article>
          )}

          {(page === "overview" || page === "environmental" || page === "explain") && (
            <div className="observation-columns">
              <article className="card">
                <h2>{ws.city} · Environmental Driver Analysis</h2>
                <p className="muted">Climate zone: {ws.environmental_drivers.climate_zone}</p>
                <ul style={{ marginTop: 8, paddingLeft: 18 }}>
                  {ws.environmental_drivers.drivers.map((d) => <li key={d}>{d}</li>)}
                </ul>
                <p className="muted" style={{ marginTop: 8 }}>
                  Indicators: {ws.environmental_drivers.indicators.join(" · ")}
                </p>
              </article>

              <article className="card">
                <h2>{ws.city} · AI Driver Association Breakdown</h2>
                <p className="muted">Descriptive regional driver weights (not causal cooling estimates).</p>
                <div style={{ height: 190, marginTop: 8 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={driverWeights} layout="vertical">
                      <CartesianGrid stroke="rgba(146,155,166,0.16)" strokeDasharray="3 3" />
                      <XAxis type="number" domain={[0, 100]} stroke="#929BA6" fontSize={11} />
                      <YAxis type="category" dataKey="driver" width={170} stroke="#929BA6" fontSize={11} />
                      <Tooltip contentStyle={{ background: "#10151C", border: "1px solid #202A34", color: "#FCF4EA" }} />
                      <Bar dataKey="associationScore" name="Driver Index" fill="#C76B3D" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </article>
            </div>
          )}

          {(page === "overview" || page === "risk") && (
            <article className="card">
              <h2>{ws.city} · Heat Risk &amp; Vulnerability Intelligence</h2>
              <p>{ws.heat_risk.methodology}</p>
              <p style={{ marginTop: 6 }}>
                Current Hazard Level: <strong>{ws.heat_risk.hazard_level}</strong> · Apparent Temperature:{" "}
                <strong>{ws.heat_risk.apparent_temperature_c != null ? `${ws.heat_risk.apparent_temperature_c.toFixed(1)} °C` : "Unavailable"}</strong>
              </p>
              <ul className="muted" style={{ marginTop: 8, paddingLeft: 18 }}>
                {ws.heat_risk.limitations.map((l) => <li key={l}>{l}</li>)}
              </ul>
            </article>
          )}

          {(page === "overview" || page === "simulator") && (
            <MitigationSimulator3D
              city={ws.city}
              baselineLstC={ws.realtime_map.core.apparent_temperature_c ?? 38.0}
            />
          )}

          {(page === "overview" || page === "optimizer") && (
            <article className="card">
              <h2>{ws.city} · Geospatial Intervention Optimization</h2>
              <p className="muted">{ws.geospatial_optimization.solver_framework}</p>
              <div className="observation-table" style={{ marginTop: 10 }}>
                <table>
                  <thead>
                    <tr>
                      <th>Rank</th>
                      <th>Intervention</th>
                      <th>Target Heating Spot</th>
                      <th>Physical Constraints</th>
                      <th>Estimated Cooling</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ws.geospatial_optimization.recommendations.map((rec) => (
                      <tr key={rec.rank}>
                        <td>#{rec.rank}</td>
                        <td>{rec.intervention}</td>
                        <td>{rec.target_sector}</td>
                        <td>{rec.constraints}</td>
                        <td>{rec.estimated_cooling_c}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div style={{ marginTop: 12, display: "flex", alignItems: "center", gap: 12 }}>
                <button type="button" onClick={() => setApprovedPlan((v) => !v)}>
                  {approvedPlan ? `Plan Approved for ${ws.city} ✓` : "Approve Mitigation Plan (Human-in-the-Loop)"}
                </button>
                <span className="muted">
                  {approvedPlan ? "Human approval recorded in session." : "Awaiting human planner sign-off."}
                </span>
              </div>
            </article>
          )}

          {(page === "overview" || page === "assistant") && (
            <article className="card">
              <h2>{ws.city} · AI Operations Center (RAG)</h2>
              <p className="muted">Grounded in {ws.city}'s live Open-Meteo telemetry, OpenAQ stations, drivers, and physical-constraint plan.</p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (question.trim()) rag.mutate(question.trim());
                }}
                style={{ display: "flex", gap: 8, marginTop: 10, flexWrap: "wrap" }}
              >
                <input
                  aria-label="Ask RAG assistant"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  style={{ flex: 1, minWidth: 260 }}
                />
                <button type="submit" disabled={rag.isPending}>
                  {rag.isPending ? "Retrieving & Analyzing…" : "Ask RAG Assistant"}
                </button>
              </form>
              {rag.data && (
                <div style={{ marginTop: 12 }}>
                  <p><strong>Grounded Answer ({rag.data.provider || "rag"}):</strong> {rag.data.answer}</p>
                  <div style={{ marginTop: 8, display: "grid", gap: 6 }}>
                    {rag.data.sources.map((s) => (
                      <div key={s.id} style={{ fontSize: 12, padding: 8, background: "#10151C", borderRadius: 6, border: "1px solid #202A34" }}>
                        <strong>[{s.id}] {s.title}:</strong> {s.snippet}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </article>
          )}

          {page === "reports" && (
            <article className="card">
              <h2>{ws.city} · Evidence-Backed City Report</h2>
              <p className="muted">Export {ws.city}'s live telemetry, heating spots, environmental drivers, and optimization plan.</p>
              <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
                <button type="button" onClick={downloadMarkdown}>Download Study Report (.md)</button>
                <button type="button" onClick={downloadJson}>Download City Data (.json)</button>
              </div>
              <pre style={{ marginTop: 12, background: "#10151C", padding: 12, borderRadius: 8, overflowX: "auto", fontSize: 12 }}>
                {markdownReport}
              </pre>
            </article>
          )}
        </>
      )}
    </section>
  );
};
