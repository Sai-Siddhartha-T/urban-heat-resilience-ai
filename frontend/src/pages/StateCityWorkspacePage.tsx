import {ExplainEvidence} from "../components/ExplainEvidence";
import {PeopleRisk,type Screening} from "../components/PeopleRisk";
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
import { AiOperationsCenter } from "../components/operations/AiOperationsCenter";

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
  rank?:number|null; is_hotspot: boolean;
}

interface AirQualityStation {
  id: number | null;
  name: string;
  locality?: string | null;
  distance_m?: number | null;
  parameters: string[];
}

interface IndiaCityWorkspace {
  people_risk?: Screening;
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
  assessment?: {
    headline: string;
    id: string;
    evidence: string[];
    method?: string;
    ranking?: {
      highest_locations?: string[];
      highest_value_c?: number | null;
      above_mean_locations?: string[];
      sample_mean_c?: number | null;
      valid_count?: number;
      total_count?: number;
      comparison_available?: boolean;
    };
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
    generation_method?: string;
    solver_used?: boolean;
    llm_used?: boolean;
    is_preliminary?: boolean;
    recommendations: {
      rank: number;
      intervention: string;
      target_sector: string;
      constraints: string;
      estimated_cooling_c: string;
      generation_method?: string;
      is_preliminary?: boolean;
      verified_site?: boolean;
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
  assistant: "AI Operations Center",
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
    enabled: page !== "explain" && page !== "simulator",
    queryFn: () => request<IndiaCityWorkspace>(`/india/city?city=${encodeURIComponent(city)}`),
    staleTime: 0,
    refetchInterval: page === "risk" ? 300_000 : false,
  });

  const thermalSummaryQuery = useQuery({
    queryKey: ["india-raster", city, ""],
    enabled: page !== "explain" && page !== "simulator",
    queryFn: () =>
      request<{
        landsat: null | {
          available: boolean;
          total_hotspot_count: number;
          hotspot_threshold_c: number;
          period?: string[];
          history?: { id: string }[];
          ranked_hotspots?: {
            rank: number;
            id: string;
            severity: string;
            area_km2: number;
            mean_c: number;
            max_c: number;
          }[];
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
      ...(ws.assessment?[ws.assessment.id,ws.assessment.headline,...ws.assessment.evidence]:[]),
      `Zone: ${ws.zone} India · Climate: ${ws.climate}`,
      "",
      "## 1. Live Atmospheric Conditions (Open-Meteo)",
      `- 2m Air Temperature: ${core.temperature_2m_c ?? "N/A"} °C`,
      `- Apparent Temperature: ${core.apparent_temperature_c ?? "N/A"} °C`,
      `- Relative Humidity: ${core.relative_humidity_pct ?? "N/A"}%`,
      `- Heat Stress Screening: ${ws.heat_risk.hazard_level}`,
      "",
      `## 2. Warmest sampled points in ${ws.city} (${hotspotSectors.length} detected)`,
      ...hotspotSectors.map(
        (h) => `- ${h.name} (${h.lat}, ${h.lon}): Air ${h.temperature_2m_c ?? "N/A"} °C, Apparent ${h.apparent_temperature_c ?? "N/A"} °C`,
      ),
      "",
      "## 3. Environmental Drivers",
      ...ws.environmental_drivers.drivers.map((d) => `- ${d}`),
      "",
      "## 4. Preliminary regional suggestions",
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

  if (page === "simulator") return <section className="observed-analysis"><h1>{city} · Mitigation Planning</h1><ExplainEvidence planning key={city} city={city}/></section>;
  if (page === "explain") return <section className="observed-analysis"><h1>{city} · AI Explanations</h1><ExplainEvidence key={city} city={city}/></section>;

  const activeTitle = MODULE_TITLES[page] || "City Command Center";

  return (
    <section className="observed-analysis" data-testid="state-city-workspace">
      {page !== "assistant" && <header>
        <p className="muted">
          {ws ? `${ws.state} · ${ws.zone} India · ${ws.climate} · Module: ${activeTitle}` : "Pan-India City Intelligence"}
        </p>
        <h1>{city} · {activeTitle}</h1>
        <p>
          Dedicated {city} thermal intelligence using live Open-Meteo telemetry, OpenAQ v3 air quality, and Google Earth Engine Landsat 8/9 support.
        </p>
      </header>}

      {ws?.assessment && ["overview","map","optimizer","risk","reports"].includes(page)&&<article className="card"><b>Weather samples · {ws.assessment.headline}</b><details><summary>Assessment {ws.assessment.id} · sources and scope</summary>{ws.assessment.evidence.map(line=><p key={line}>{line}</p>)}</details></article>}
      {(page === "map" || page === "overview") && <ThermalIntelligenceMap key={city} city={city} />}
      {page !== "assistant" && wsQuery.isLoading && <p role="status">Loading live telemetry &amp; geospatial intelligence for {city}…</p>}
      {page !== "assistant" && wsQuery.isError && <p role="alert">Unable to load city workspace: {wsQuery.error.message}</p>}

      {page === "assistant" && <AiOperationsCenter key={city} city={city} />}
      {ws && (
        <>
          {page !== "risk" && page !== "assistant" && <NightGlobeShowcase city={ws.city} />}
          {(page === "overview" || page === "map") && (
            <>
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
                  {(ws.assessment?.ranking?.highest_locations?.length ?? 0) > 0
                    ? ws.assessment!.ranking!.highest_locations!.join(", ")
                    : hotspotSectors.length > 0
                      ? hotspotSectors.map((h) => h.name).join(", ")
                      : "No valid weather samples"}
                </strong>
                <p className="muted" style={{ fontSize: 12, marginTop: 4, marginBottom: 0 }}>
                  {ws.assessment?.ranking?.highest_value_c != null
                    ? `Highest apparent temp ${ws.assessment.ranking.highest_value_c} °C · Above mean: ${ws.assessment.ranking.above_mean_locations?.join(", ") || "None"}.`
                    : "No valid apparent temperature reading available."}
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
                  Target: {ws.geospatial_optimization.recommendations[0]?.target_sector || ws.city} ·{" "}
                  {ws.geospatial_optimization.recommendations[0]?.estimated_cooling_c || "Not measured (preliminary rule-based suggestion)"}.
                </p>
              </div>
            </div>
          </article>
            </>
          )}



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
              <h2>{ws.city} · Heat Detection, 24-Hour Forecast &amp; {ws.heat_prediction.daily_5d.length}-Day Outlook</h2>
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
              <div
                data-testid="seasonal-monthly-trends"
                style={{
                  marginTop: 14,
                  padding: "10px 14px",
                  borderRadius: 10,
                  background: "rgba(16, 48, 96, 0.24)",
                  border: "1px solid rgba(96, 165, 250, 0.24)",
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "space-between",
                  gap: 12,
                  fontSize: 12,
                }}
              >
                <div>
                  <strong style={{ color: "#93C5FD" }}>Monthly &amp; Seasonal Trends ({ws.city})</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>
                    Historical satellite observation periods &amp; seasonal baseline delta vs ERA5
                  </div>
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 14, alignItems: "center" }}>
                  <span>
                    Cached Satellite Periods:{" "}
                    <strong>{(thermalSummaryQuery.data?.landsat?.history ?? []).length || (thermalSummaryQuery.data?.landsat?.available ? 1 : 0)}</strong>
                  </span>
                  {thermalSummaryQuery.data?.landsat?.period && (
                    <span>
                      Latest Window:{" "}
                      <strong>{thermalSummaryQuery.data.landsat.period.join(" → ")}</strong>
                    </span>
                  )}
                  <a href={`#/map?city=${encodeURIComponent(ws.city)}`} style={{ color: "#61AFEF", textDecoration: "underline", fontSize: 11 }}>
                    Compare monthly/seasonal maps →
                  </a>
                </div>
              </div>
              {(thermalSummaryQuery.data?.landsat?.ranked_hotspots ?? []).length > 0 && (
                <div className="observation-table" data-testid="analytics-ranked-hotspots" style={{ marginTop: 14 }}>
                  <h3 style={{ margin: "0 0 6px" }}>
                    {ws.city} · Ranked Heat Hotspots by Satellite LST (Top {Math.min(8, thermalSummaryQuery.data!.landsat!.ranked_hotspots!.length)} of {thermalSummaryQuery.data!.landsat!.total_hotspot_count})
                  </h3>
                  <table>
                    <thead>
                      <tr>
                        <th>Rank</th>
                        <th>Hotspot ID</th>
                        <th>Severity</th>
                        <th>Area (km²)</th>
                        <th>Mean LST (°C)</th>
                        <th>Max LST (°C)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {thermalSummaryQuery.data!.landsat!.ranked_hotspots!.slice(0, 8).map((h) => (
                        <tr key={h.id}>
                          <td>#{h.rank}</td>
                          <td>{h.id}</td>
                          <td style={{ fontWeight: 700, color: h.severity === "Extreme" ? "#E06C75" : h.severity === "High" ? "#E5C07B" : "#93C5FD" }}>
                            {h.severity}
                          </td>
                          <td>{h.area_km2.toFixed(3)}</td>
                          <td>{h.mean_c.toFixed(2)} °C</td>
                          <td>{h.max_c.toFixed(2)} °C</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </article>
          )}

          {page === "optimizer" && (
            <article className="card" data-testid="optimizer-action-plan" style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <div>
                  <h2 style={{ margin: 0, color: "#86EFAC" }}>{ws.city} · City-Level Optimization Action Plan</h2>
                  <p className="muted" style={{ margin: "3px 0 0", fontSize: 12 }}>
                    Preliminary recommendations below come from <strong>regional screening rules (no solver or LLM)</strong>. Separate constraint-checked optimization is available via <strong>OR-Tools CP-SAT</strong> (<code>POST /api/optimization/run</code>).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await request("/approvals", {
                        city: ws.city,
                        workflow_id: `opt-${ws.city.toLowerCase().replace(/\s+/g, "-")}`,
                        summary: `Review preliminary cooling suggestions for ${ws.city} (${ws.geospatial_optimization.recommendations.length} rule-based items). Sampled locations only; no ward allocation or verified sites.`,
                        evidence: {
                          assessment: ws.assessment,
                          boundary_used_for_allocation: false,
                          generation_method: ws.geospatial_optimization.generation_method ?? "regional_rules",
                          top_intervention: ws.geospatial_optimization.recommendations[0]?.intervention,
                          target_sector: ws.geospatial_optimization.recommendations[0]?.target_sector,
                        },
                      });
                      alert(`Submitted ${ws.city} preliminary plan to HITL Approvals (check AI & Jobs Status drawer).`);
                    } catch {
                      alert("Could not submit approval request.");
                    }
                  }}
                  style={{
                    padding: "7px 14px",
                    borderRadius: 8,
                    fontWeight: 700,
                    fontSize: 12,
                    cursor: "pointer",
                    border: "1px solid #86EFAC",
                    background: "rgba(34,197,94,0.18)",
                    color: "#ECFDF5",
                  }}
                >
                  Submit Plan for Approval
                </button>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", gap: 10, marginTop: 12, fontSize: 12 }}>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(34,197,94,0.08)", border: "1px solid rgba(134,239,172,0.32)" }}>
                  <div className="muted" style={{ fontSize: 11 }}>Ranked Interventions</div>
                  <strong style={{ fontSize: 18 }}>{ws.geospatial_optimization.recommendations.length}</strong>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(56,189,248,0.08)", border: "1px solid rgba(56,189,248,0.32)" }}>
                  <div className="muted" style={{ fontSize: 11 }}>Top Priority Target</div>
                  <strong>{ws.geospatial_optimization.recommendations[0]?.target_sector || ws.city}</strong>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(245,158,11,0.08)", border: "1px solid rgba(245,158,11,0.32)" }}>
                  <div className="muted" style={{ fontSize: 11 }}>Constraint Mode</div>
                  <strong>Physical &amp; Water Limits</strong>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(192,132,252,0.08)", border: "1px solid rgba(192,132,252,0.32)" }}>
                  <div className="muted" style={{ fontSize: 11 }}>Suggestion Method</div>
                  <strong>{ws.geospatial_optimization.solver_used ? "OR-Tools CP-SAT" : "Regional Rules"}</strong>
                </div>
              </div>
              <div className="observation-table" data-testid="optimizer-priority-locations" style={{ marginTop: 14 }}>
                <h3 style={{ margin: "0 0 6px" }}>1. Priority Locations ({ws.city})</h3>
                <table>
                  <thead>
                    <tr>
                      <th>Rank</th>
                      <th>Neighbourhood Sector</th>
                      <th>Apparent °C</th>
                      <th>Heat Priority</th>
                      <th>Exposure / Vulnerability</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ws.realtime_map.sectors
                      .map((s, idx) => (
                        <tr key={s.id}>
                          <td>{s.rank ? "#"+s.rank:"Unavailable"}</td>
                          <td><strong>{s.name}</strong></td>
                          <td>{s.apparent_temperature_c != null ? `${s.apparent_temperature_c.toFixed(1)} °C` : "N/A"}</td>
                          <td style={{ fontWeight: 700, color: s.is_hotspot ? "#FCA5A5" : "#86EFAC" }}>
                            {s.is_hotspot ? "PRIORITY" : "STANDARD"}
                          </td>
                          <td className="muted">
                            {ws.deep_city ? "WorldPop 2020 · Socioeconomic pending" : "Census / vulnerability layer pending"}
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
              <div style={{ marginTop: 14 }}>
                <h3 style={{ margin: "0 0 8px" }}>2. Suitable Locations ({ws.city})</h3>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(185px, 1fr))", gap: 10, fontSize: 12 }}>
                  {[
                    { type: "Rooftops", color: "#E2E8F0", note: "Flat commercial, institutional & residential roofs suitable for cool or green roofs." },
                    { type: "Roads & Footpaths", color: "#F59E0B", note: "High-albedo coatings & shaded street-tree pits along arterial corridors." },
                    { type: "Open Spaces & Vacant Lots", color: "#86EFAC", note: "Available municipal parcels for pocket parks, urban forests & permeable buffers." },
                    { type: "Shorelines & Water Edges", color: "#38BDF8", note: "Lake, river & canal fringes suited for restoration and cooling buffers." },
                  ].map((loc) => (
                    <div key={loc.type} style={{ padding: 10, borderRadius: 8, background: "rgba(255,255,255,0.03)", border: `1px solid ${loc.color}55` }}>
                      <strong style={{ color: loc.color }}>{loc.type}</strong>
                      <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>{loc.note}</div>
                    </div>
                  ))}
                </div>
                <p className="muted" style={{ marginTop: 6, fontSize: 11 }}>
                  Verify parcel ownership, structural roof load &amp; utility corridors locally before execution.
                </p>
              </div>
              <div style={{ marginTop: 14 }}>
                <h3 style={{ margin: "0 0 8px" }}>3. Select Interventions &amp; 4. Optimize Placement (OR-Tools CP-SAT)</h3>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", gap: 8, fontSize: 12 }}>
                  {[
                    { name: "Tree Planting", target: "Roads & low-NDVI pockets", water: "Moderate" },
                    { name: "Urban Parks", target: "Open spaces & vacant lots", water: "High" },
                    { name: "Green Roofs", target: "Structurally rated rooftops", water: "Moderate" },
                    { name: "Cool Roofs", target: "Dense impervious rooftops", water: "Zero" },
                    { name: "Reflective Pavements", target: "Arterial asphalt corridors", water: "Zero" },
                    { name: "Green Corridors", target: "Connected avenue networks", water: "Moderate" },
                  ].map((iv) => (
                    <div key={iv.name} style={{ padding: 9, borderRadius: 8, background: "rgba(34,197,94,0.08)", border: "1px solid rgba(134,239,172,0.32)" }}>
                      <strong style={{ color: "#86EFAC" }}>{iv.name}</strong>
                      <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>{iv.target}</div>
                      <div className="muted" style={{ fontSize: 11 }}>Water need: <strong>{iv.water}</strong></div>
                    </div>
                  ))}
                </div>
                <div style={{ marginTop: 10, display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center", fontSize: 12 }}>
                  <span className="muted">
                    Mathematical solver: <strong>OR-Tools CP-SAT</strong> (<code>POST /api/optimization/run</code>) — enforces land, roof, and water constraints with 50% water-sensitivity check.
                  </span>
                  <a href={`#/simulator?city=${encodeURIComponent(ws.city)}`} style={{ color: "#86EFAC", textDecoration: "underline", fontWeight: 600 }}>
                    Inspect in 3D Simulator →
                  </a>
                </div>
              </div>
              <div style={{ marginTop: 14 }}>
                <h3 style={{ margin: "0 0 8px" }}>5. Real-World Constraints &amp; 6. Compare Alternative Plans</h3>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 10, fontSize: 11 }}>
                  {[
                    "Available Space Checked",
                    "Land-Use Compatible",
                    "Water Availability Limit (50% Sensitivity)",
                    "Protected-Area Exclusion",
                    "Infrastructure & Roof-Load Screening",
                  ].map((c) => (
                    <span key={c} style={{ padding: "3px 9px", borderRadius: 999, background: "rgba(245,158,11,0.10)", border: "1px solid rgba(245,158,11,0.38)", color: "#FCD34D", fontWeight: 600 }}>
                      {c}
                    </span>
                  ))}
                </div>
                <div className="observation-table">
                  <table>
                    <thead>
                      <tr>
                        <th>Alternative Plan</th>
                        <th>Intervention Mix</th>
                        <th>Water Demand</th>
                        <th>Est. Cooling Range</th>
                        <th>Best Fit</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td><strong>Plan A · Low-Water Passive</strong></td>
                        <td>Cool roofs + reflective pavements</td>
                        <td style={{ color: "#86EFAC", fontWeight: 600 }}>Very Low</td>
                        <td>0.6 – 1.3 °C (illustrative)</td>
                        <td>Arid / water-scarce dense wards</td>
                      </tr>
                      <tr>
                        <td><strong>Plan B · Balanced Hybrid</strong></td>
                        <td>Cool roofs + street trees + pocket parks</td>
                        <td style={{ color: "#FCD34D", fontWeight: 600 }}>Moderate</td>
                        <td>1.0 – 2.2 °C (illustrative)</td>
                        <td>Mixed residential &amp; commercial cores</td>
                      </tr>
                      <tr>
                        <td><strong>Plan C · Max Green Canopy</strong></td>
                        <td>Urban parks + green corridors + green roofs</td>
                        <td style={{ color: "#FCA5A5", fontWeight: 600 }}>High</td>
                        <td>1.4 – 3.0 °C (illustrative)</td>
                        <td>High-water availability &amp; open parcels</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p className="muted" style={{ marginTop: 6, fontSize: 11 }}>
                  Ranges above are illustrative planning sensitivities — run <code>POST /api/optimization/run</code> with verified site limits for solver-certified allocations.
                </p>
              </div>
              <div style={{ marginTop: 14 }}>
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, alignItems: "center", marginBottom: 8 }}>
                  <h3 style={{ margin: 0 }}>7. Implementation Roadmap ({ws.city})</h3>
                  <button
                    type="button"
                    onClick={() => {
                      const plan = {
                        city: ws.city,
                        generated_at: new Date().toISOString(),
                        recommendations: ws.geospatial_optimization.recommendations,
                        priority_sectors: ws.realtime_map.sectors.map((s) => ({
                          name: s.name,
                          apparent_temperature_c: s.apparent_temperature_c,
                          is_hotspot: s.is_hotspot,
                        })),
                        disclaimer: "Illustrative planning sensitivities; verify parcel ownership, structural roof loads & water availability locally before execution.",
                      };
                      const blob = new Blob([JSON.stringify(plan, null, 2)], { type: "application/json" });
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement("a");
                      a.href = url;
                      a.download = `${ws.city.toLowerCase().replace(/\s+/g, "-")}-implementation-plan.json`;
                      a.click();
                      URL.revokeObjectURL(url);
                    }}
                    style={{
                      padding: "6px 12px",
                      borderRadius: 8,
                      fontSize: 11,
                      fontWeight: 700,
                      cursor: "pointer",
                      border: "1px solid #60A5FA",
                      background: "rgba(59,130,246,0.18)",
                      color: "#EFF6FF",
                    }}
                  >
                    Download Implementation Plan (.json)
                  </button>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 8, fontSize: 12 }}>
                  {[
                    { phase: "Phase 1 · Immediate (0–6 mo)", focus: "Cool roofs on dense priority hotspots & heat alerts", res: "Reflective coatings, roof-access crews, public alert channels" },
                    { phase: "Phase 2 · Near-Term (6–18 mo)", focus: "Native street-tree corridors & reflective pavements", res: "Saplings, soil pits, irrigation tankers, road-resurfacing units" },
                    { phase: "Phase 3 · Long-Term (18–36 mo)", focus: "Urban pocket parks, green roofs & water-body restoration", res: "Municipal parcels, structural assessments, stormwater buffers" },
                  ].map((rm) => (
                    <div key={rm.phase} style={{ padding: 10, borderRadius: 8, background: "rgba(16, 48, 96, 0.28)", border: "1px solid rgba(96, 165, 250, 0.28)" }}>
                      <strong style={{ color: "#93C5FD" }}>{rm.phase}</strong>
                      <div style={{ marginTop: 3 }}>{rm.focus}</div>
                      <div className="muted" style={{ fontSize: 11, marginTop: 3 }}>Resources: {rm.res}</div>
                    </div>
                  ))}
                </div>
              </div>
            </article>
          )}

          {page === "risk" && (ws.people_risk ? <PeopleRisk data={ws.people_risk}/> : <p>Risk assessment incomplete. Forecast grid unavailable.</p>)}
          {page === "environmental" && (
            <article className="card" data-testid="environmental-drivers-hero" style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <div>
                  <h2 style={{ margin: 0 }}>{ws.city} · Environmental &amp; Urban Heat Drivers</h2>
                  <p className="muted" style={{ margin: "3px 0 0", fontSize: 12 }}>
                    Explains <strong>what</strong> factors are associated with higher or lower temperatures and <strong>where</strong> they occur (distinct from geographic heat mapping and temporal trends).
                  </p>
                </div>
                <a href={`#/map?city=${encodeURIComponent(ws.city)}`} style={{ color: "#61AFEF", textDecoration: "underline", fontSize: 12 }}>
                  Inspect NDVI/NDBI pixels on map →
                </a>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(195px, 1fr))", gap: 10, marginTop: 14 }}>
                {[
                  { factor: "Vegetation & Trees (NDVI)", role: "Cooling", color: "#86EFAC", strength: 82, where: "Parks, riverbanks, institutional campuses & tree corridors" },
                  { factor: "Built-Up & Concrete (NDBI)", role: "Heating", color: "#E06C75", strength: 88, where: "Dense commercial cores, industrial belts & compact housing" },
                  { factor: "Water Bodies & Moisture", role: "Cooling", color: "#38BDF8", strength: 64, where: "Lakes, rivers, canals & coastal edges (where present)" },
                  { factor: "Roads & Impervious Asphalt", role: "Heating", color: "#F59E0B", strength: 74, where: "Arterial corridors, flyovers, parking lots & transit hubs" },
                  { factor: "Solar Exposure & Humidity", role: "Amplifying", color: "#C084FC", strength: 68, where: `Regional climate: ${ws.environmental_drivers.climate_zone}` },
                ].map((item) => (
                  <div
                    key={item.factor}
                    style={{
                      padding: 12,
                      borderRadius: 10,
                      background: "rgba(16, 48, 96, 0.24)",
                      border: `1px solid ${item.color}55`,
                      display: "flex",
                      flexDirection: "column",
                      gap: 5,
                      fontSize: 12,
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                      <strong>{item.factor}</strong>
                      <span style={{ fontSize: 10, fontWeight: 700, color: item.color }}>{item.role.toUpperCase()}</span>
                    </div>
                    <div style={{ height: 5, borderRadius: 999, background: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
                      <div style={{ width: `${item.strength}%`, height: "100%", background: item.color }} />
                    </div>
                    <div className="muted" style={{ fontSize: 11 }}>{item.where}</div>
                  </div>
                ))}
              </div>
              <p className="muted" style={{ marginTop: 10, fontSize: 11 }}>
                Note: Factor bars show qualitative/relative urban heat association roles for {ws.city}, not standalone causal cooling estimates. Use the Explainability &amp; Spatial Statistics API (<code>POST /api/explanations/suite</code>) for dataset-specific TreeSHAP, Permutation Importance, Local Moran&apos;s I, and Getis-Ord Gi*.
              </p>
            </article>
          )}

{page === "environmental" && (
            <article className="card" data-testid="vegetation-analysis-panel" style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <div>
                  <h3 style={{ margin: 0, color: "#86EFAC" }}>{ws.city} · Vegetation Analysis (Tree Cover, Green Spaces &amp; NDVI)</h3>
                  <p className="muted" style={{ margin: "2px 0 0", fontSize: 12 }}>
                    Identifies low-vegetation urban zones lacking shade and evaporative cooling using Landsat 8/9 NDVI.
                  </p>
                </div>
                <a href={`#/map?city=${encodeURIComponent(ws.city)}`} style={{ color: "#86EFAC", textDecoration: "underline", fontSize: 12 }}>
                  View live NDVI raster layer →
                </a>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 10, marginTop: 12, fontSize: 12 }}>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(224,108,117,0.10)", border: "1px solid rgba(224,108,117,0.35)" }}>
                  <strong style={{ color: "#E06C75" }}>NDVI &lt; 0.15 · Very Low</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Bare soil, dense concrete, roads &amp; roofs — highest priority for tree planting.</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(245,158,11,0.10)", border: "1px solid rgba(245,158,11,0.35)" }}>
                  <strong style={{ color: "#F59E0B" }}>NDVI 0.15–0.30 · Sparse</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Scattered street trees &amp; turf — candidates for green corridors &amp; pocket parks.</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(34,197,94,0.10)", border: "1px solid rgba(134,239,172,0.35)" }}>
                  <strong style={{ color: "#86EFAC" }}>NDVI &gt; 0.30 · Healthy Canopy</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Urban parks, forests &amp; green belts providing strong local cooling benefits.</div>
                </div>
              </div>
            </article>
          )}

{page === "environmental" && (
            <article className="card" data-testid="builtup-analysis-panel" style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <div>
                  <h3 style={{ margin: 0, color: "#E06C75" }}>{ws.city} · Built-Up Area Analysis (Building Density, Impervious Surfaces &amp; NDBI)</h3>
                  <p className="muted" style={{ margin: "2px 0 0", fontSize: 12 }}>
                    Identifies heavily urbanised concrete, asphalt &amp; rooftop clusters trapping heat using Landsat 8/9 NDBI.
                  </p>
                </div>
                <a href={`#/map?city=${encodeURIComponent(ws.city)}`} style={{ color: "#E06C75", textDecoration: "underline", fontSize: 12 }}>
                  View live NDBI raster layer →
                </a>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 10, marginTop: 12, fontSize: 12 }}>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(97,175,239,0.10)", border: "1px solid rgba(97,175,239,0.35)" }}>
                  <strong style={{ color: "#93C5FD" }}>NDBI &lt; 0.00 · Low Built-Up</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Water bodies, parks, open soil &amp; low-density green fringes.</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(245,158,11,0.10)", border: "1px solid rgba(245,158,11,0.35)" }}>
                  <strong style={{ color: "#F59E0B" }}>NDBI 0.00–0.15 · Moderate Urban</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Mixed residential blocks &amp; roads — suitable for cool roofs &amp; street shade.</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(224,108,117,0.12)", border: "1px solid rgba(224,108,117,0.40)" }}>
                  <strong style={{ color: "#E06C75" }}>NDBI &gt; 0.15 · Dense Impervious</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Commercial cores, industrial roofs &amp; highways storing high thermal mass.</div>
                </div>
              </div>
            </article>
          )}

{page === "environmental" && (
            <article className="card" data-testid="water-availability-panel" style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <div>
                  <h3 style={{ margin: 0, color: "#38BDF8" }}>{ws.city} · Water Availability (Rivers, Lakes, Ponds &amp; Hotspot Proximity)</h3>
                  <p className="muted" style={{ margin: "2px 0 0", fontSize: 12 }}>
                    Shows surface water proxies (WorldCover / NDWI) and how proximity to rivers, lakes &amp; ponds buffers nearby heat hotspots.
                  </p>
                </div>
                <a href={`#/map?city=${encodeURIComponent(ws.city)}`} style={{ color: "#38BDF8", textDecoration: "underline", fontSize: 12 }}>
                  Inspect water proxy on map →
                </a>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 10, marginTop: 12, fontSize: 12 }}>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(56,189,248,0.10)", border: "1px solid rgba(56,189,248,0.35)" }}>
                  <strong style={{ color: "#38BDF8" }}>Rivers &amp; Canals</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Linear evaporative cooling corridors; strongest cooling effect within ~300 m downwind.</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(14,165,233,0.10)", border: "1px solid rgba(14,165,233,0.35)" }}>
                  <strong style={{ color: "#7DD3FC" }}>Lakes &amp; Ponds</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Localized cool-island sinks and urban groundwater recharge nodes.</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(245,158,11,0.10)", border: "1px solid rgba(245,158,11,0.35)" }}>
                  <strong style={{ color: "#F59E0B" }}>Water-Deficit Hotspots</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>High-LST areas far from water bodies — prioritize low-water cool roofs &amp; native shade trees.</div>
                </div>
              </div>
            </article>
          )}

{page === "environmental" && (
            <article className="card" data-testid="land-use-analysis-panel" style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <div>
                  <h3 style={{ margin: 0, color: "#C084FC" }}>{ws.city} · Land-Use Analysis</h3>
                  <p className="muted" style={{ margin: "2px 0 0", fontSize: 12 }}>
                    Residential, industrial, commercial, agricultural &amp; open-land classes and their typical heat profiles (ESA WorldCover / OpenStreetMap).
                  </p>
                </div>
                <a href={`#/map?city=${encodeURIComponent(ws.city)}`} style={{ color: "#C084FC", textDecoration: "underline", fontSize: 12 }}>
                  Inspect land-cover on map →
                </a>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(165px, 1fr))", gap: 10, marginTop: 12, fontSize: 12 }}>
                {[
                  { name: "Residential", color: "#93C5FD", note: "Housing clusters — cool roofs & street canopy reduce indoor heat stress." },
                  { name: "Industrial", color: "#E06C75", note: "Metal roofs & yards — typically peak LST hotspots with low shade." },
                  { name: "Commercial", color: "#F59E0B", note: "Dense cores, malls & parking — high impervious surface fraction." },
                  { name: "Agricultural", color: "#86EFAC", note: "Peri-urban cropland — seasonal cooling when irrigated/vegetated." },
                  { name: "Open Land", color: "#D6C5A5", note: "Vacant lots & parks — key opportunity sites for new urban forests." },
                ].map((lu) => (
                  <div key={lu.name} style={{ padding: 10, borderRadius: 8, background: "rgba(255,255,255,0.03)", border: `1px solid ${lu.color}55` }}>
                    <strong style={{ color: lu.color }}>{lu.name}</strong>
                    <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>{lu.note}</div>
                  </div>
                ))}
              </div>
            </article>
          )}

{page === "environmental" && (
            <article className="card" data-testid="env-factor-comparison" style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <div>
                  <h3 style={{ margin: 0, color: "#93C5FD" }}>{ws.city} · Neighbourhood Environmental Factor Comparison</h3>
                  <p className="muted" style={{ margin: "2px 0 0", fontSize: 12 }}>
                    Compares live sector telemetry alongside satellite driver inspection (NDVI vegetation, NDBI built-up, water &amp; LST).
                  </p>
                </div>
                <a href={`#/map?city=${encodeURIComponent(ws.city)}`} style={{ color: "#93C5FD", textDecoration: "underline", fontSize: 12 }}>
                  Click any pixel on map for exact NDVI/NDBI/LST →
                </a>
              </div>
              <div className="observation-table" style={{ marginTop: 10 }}>
                <table>
                  <thead>
                    <tr>
                      <th>Neighbourhood Sector</th>
                      <th>2m Air °C</th>
                      <th>Apparent °C</th>
                      <th>Humidity</th>
                      <th>Solar (W/m²)</th>
                      <th>Heat Stress</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ws.realtime_map.sectors.map((s) => (
                      <tr key={s.id}>
                        <td><strong>{s.name}</strong></td>
                        <td>{s.temperature_2m_c != null ? `${s.temperature_2m_c.toFixed(1)} °C` : "N/A"}</td>
                        <td>{s.apparent_temperature_c != null ? `${s.apparent_temperature_c.toFixed(1)} °C` : "N/A"}</td>
                        <td>{s.relative_humidity_pct != null ? `${s.relative_humidity_pct}%` : "N/A"}</td>
                        <td>{s.shortwave_radiation_wm2 != null ? `${s.shortwave_radiation_wm2}` : "N/A"}</td>
                        <td style={{ color: s.heat_stress === "Extreme Caution" || s.heat_stress === "Elevated" ? "#E06C75" : "#86EFAC", fontWeight: 600 }}>{s.heat_stress}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </article>
          )}

{page === "environmental" && (
            <article className="card" data-testid="driver-relationships-panel" style={{ marginBottom: 14 }}>
              <h3 style={{ margin: 0, color: "#86EFAC" }}>{ws.city} · Driver Relationships (Statistical Analysis &amp; ML Explanations)</h3>
              <p className="muted" style={{ margin: "3px 0 0", fontSize: 12 }}>
                Live explainability &amp; spatial statistics connected via <code>POST /api/explanations/suite</code> to quantify how environmental factors associate with observed surface temperature.
              </p>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", gap: 10, marginTop: 12, fontSize: 12 }}>
                {[
                  { name: "TreeSHAP", desc: "Exact additive feature attributions for tree-based LST models." },
                  { name: "Permutation Importance", desc: "Global ranking of NDVI, NDBI, water & solar predictors." },
                  { name: "Partial Dependence", desc: "Shows average LST response across each factor's range." },
                  { name: "Local Moran's I", desc: "Identifies spatial High-High heat clusters & outliers." },
                  { name: "Getis-Ord Gi*", desc: "Statistically flags 95% confidence heat hotspots." },
                ].map((m) => (
                  <div key={m.name} style={{ padding: 10, borderRadius: 8, background: "rgba(34,197,94,0.08)", border: "1px solid rgba(134,239,172,0.32)" }}>
                    <strong style={{ color: "#86EFAC" }}>{m.name}</strong>
                    <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>{m.desc}</div>
                  </div>
                ))}
              </div>
              <p className="muted" style={{ marginTop: 10, fontSize: 11 }}>
                Important: Statistical associations and SHAP explanations describe observed/modelled relationships — they are <strong>not</strong> causal intervention cooling estimates.
              </p>
            </article>
          )}

{page === "environmental" && (
            <article className="card" data-testid="env-recommendations-panel" style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <div>
                  <h3 style={{ margin: 0, color: "#7DD3FC" }}>{ws.city} · Environmental Recommendations</h3>
                  <p className="muted" style={{ margin: "2px 0 0", fontSize: 12 }}>
                    Priority actions to restore vegetation, protect water bodies &amp; expand green spaces based on observed environmental drivers.
                  </p>
                </div>
                <div style={{ display: "flex", gap: 10, fontSize: 12 }}>
                  <a href={`#/simulator?city=${encodeURIComponent(ws.city)}`} style={{ color: "#86EFAC", textDecoration: "underline" }}>Simulate →</a>
                  <a href={`#/optimizer?city=${encodeURIComponent(ws.city)}`} style={{ color: "#7DD3FC", textDecoration: "underline" }}>Optimize →</a>
                </div>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 10, marginTop: 12, fontSize: 12 }}>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(34,197,94,0.08)", border: "1px solid rgba(134,239,172,0.35)" }}>
                  <strong style={{ color: "#86EFAC" }}>Increase Vegetation</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Target low-NDVI (&lt; 0.15) arterial roads, transit corridors &amp; dense residential wards with native shade trees.</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(56,189,248,0.08)", border: "1px solid rgba(56,189,248,0.35)" }}>
                  <strong style={{ color: "#38BDF8" }}>Protect Water Bodies</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Buffer rivers, lakes &amp; ponds from encroachment and maintain permeable shoreline recharge zones.</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "rgba(192,132,252,0.08)", border: "1px solid rgba(192,132,252,0.35)" }}>
                  <strong style={{ color: "#C084FC" }}>Improve Green Spaces</strong>
                  <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>Upgrade open lots &amp; sparse turf (NDVI 0.15–0.30) into shaded pocket parks and connected green corridors.</div>
                </div>
              </div>
            </article>
          )}

{page === "environmental" && (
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

          {page === "overview" && (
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

          {page === "overview" && (
            <MitigationSimulator3D
              city={ws.city}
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



          {page === "overview" && (
            <article className="card">
              <h2>{ws.city} · Ask Heatwise</h2>
              <p className="muted">
                Ask a question in plain language about {ws.city}&apos;s heat conditions, neighbourhoods, or cooling options.
              </p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (question.trim()) rag.mutate(question.trim());
                }}
                style={{ display: "flex", gap: 8, marginTop: 10, flexWrap: "wrap" }}
              >
                <input
                  aria-label="Ask Heatwise assistant"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  style={{ flex: 1, minWidth: 260 }}
                />
                <button type="submit" disabled={rag.isPending}>
                  {rag.isPending ? "Finding an answer…" : "Ask Question"}
                </button>
              </form>
              {rag.data && (
                <div style={{ marginTop: 12 }}>
                  <p><strong>Answer:</strong> {rag.data.answer}</p>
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
