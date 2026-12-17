import React, { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { request } from "../../services/apiClient";
import type { City } from "../../types";

interface IndiaRegion {
  id: string;
  state: string;
  city: string;
  zone: string;
  lat: number;
  lon: number;
  climate: string;
  deep_city: City | null;
  drivers: string[];
  mitigations: string[];
  satellite_status: "analysis_ready" | "on_demand_earth_engine";
  weather_status: "available" | "unavailable";
  temperature_2m_c: number | null;
  apparent_temperature_c: number | null;
  relative_humidity_pct: number | null;
  wind_speed_kmh: number | null;
  shortwave_radiation_wm2: number | null;
  heat_stress: string;
  observation_time: string | null;
}

interface IndiaRegionsResponse {
  country: string;
  total_regions: number;
  zones: string[];
  summary: {
    weather_available_count: number;
    landsat_analysis_ready_count: number;
    on_demand_regions_count: number;
  };
  provenance: {
    weather_source: string;
    satellite_source: string;
    retrieved_at: string;
    weather_error: string | null;
  };
  regions: IndiaRegion[];
}

export const IndiaRegionsPanel: React.FC<{
  onSelectCity?: (city: City) => void;
}> = ({ onSelectCity }) => {
  const [zoneFilter, setZoneFilter] = useState<string>("All");
  const [selectedRegion, setSelectedRegion] = useState<IndiaRegion | null>(null);

  const query = useQuery({
    queryKey: ["india-regions"],
    queryFn: () => request<IndiaRegionsResponse>("/india/regions"),
    staleTime: 300_000,
  });

  const filtered = useMemo(() => {
    const list = query.data?.regions ?? [];
    if (zoneFilter === "All") return list;
    return list.filter((r) => r.zone === zoneFilter);
  }, [query.data, zoneFilter]);

  return (
    <article className="card" data-testid="india-regions-panel" style={{ marginTop: 14 }}>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "center" }}>
        <div>
          <h2>Pan-India Regional Heat Intelligence (All 36 States &amp; UTs)</h2>
          <p className="muted">
            Live Open-Meteo 2m atmospheric screening across every Indian region, paired with Landsat 8/9 satellite readiness and climate-zone mitigation plans.
          </p>
        </div>
        {query.data && (
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {["All", ...query.data.zones].map((z) => (
              <button
                key={z}
                type="button"
                onClick={() => setZoneFilter(z)}
                style={{
                  padding: "5px 10px",
                  borderRadius: 6,
                  background: zoneFilter === z ? "#C76B3D" : "#202A34",
                  color: "#FCF4EA",
                }}
              >
                {z}
              </button>
            ))}
          </div>
        )}
      </div>

      {query.isLoading && <p role="status" style={{ marginTop: 10 }}>Loading Pan-India atmospheric &amp; regional coverage…</p>}
      {query.isError && <p role="alert" style={{ marginTop: 10 }}>Unable to load Pan-India regional telemetry: {query.error.message}</p>}

      {query.data && (
        <>
          <p className="muted" style={{ marginTop: 8, fontSize: 12 }}>
            {query.data.summary.weather_available_count}/{query.data.total_regions} regions reporting live Open-Meteo 2m air temperature ·{" "}
            {query.data.summary.landsat_analysis_ready_count} cities with cached Landsat 8/9 30m LST ({query.data.summary.on_demand_regions_count} on-demand via Earth Engine).
          </p>

          <div className="observation-table" style={{ maxHeight: 320, overflowY: "auto", marginTop: 10 }}>
            <table>
              <thead>
                <tr>
                  <th>State / UT</th>
                  <th>City</th>
                  <th>Zone</th>
                  <th>Air Temp</th>
                  <th>Apparent</th>
                  <th>Heat Stress</th>
                  <th>Satellite Coverage</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => (
                  <tr key={r.id}>
                    <td>{r.state}</td>
                    <td>{r.city}</td>
                    <td>{r.zone}</td>
                    <td>{r.temperature_2m_c != null ? `${r.temperature_2m_c.toFixed(1)} °C` : "Unavailable"}</td>
                    <td>{r.apparent_temperature_c != null ? `${r.apparent_temperature_c.toFixed(1)} °C` : "Unavailable"}</td>
                    <td>{r.heat_stress}</td>
                    <td>{r.satellite_status === "analysis_ready" ? "Landsat 8/9 Ready" : "On-demand GEE"}</td>
                    <td style={{ display: "flex", gap: 6 }}>
                      <button type="button" onClick={() => setSelectedRegion(r)}>
                        Inspect
                      </button>
                      {onSelectCity && (
                        <button type="button" onClick={() => onSelectCity((r.deep_city ?? r.city) as City)}>
                          Open {r.city}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selectedRegion && (
            <div style={{ marginTop: 12, padding: 12, background: "#10151C", border: "1px solid #202A34", borderRadius: 8 }}>
              <h3>
                {selectedRegion.city}, {selectedRegion.state} ({selectedRegion.zone} · {selectedRegion.climate})
              </h3>
              <p className="muted" style={{ marginTop: 4 }}>
                Humidity: {selectedRegion.relative_humidity_pct ?? "N/A"}% · Wind: {selectedRegion.wind_speed_kmh ?? "N/A"} km/h · Solar radiation: {selectedRegion.shortwave_radiation_wm2 ?? "N/A"} W/m²
              </p>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 8 }}>
                <div>
                  <strong>Why overheating occurs (Regional Drivers)</strong>
                  <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
                    {selectedRegion.drivers.map((d) => <li key={d}>{d}</li>)}
                  </ul>
                </div>
                <div>
                  <strong>Actionable Mitigation Plan</strong>
                  <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
                    {selectedRegion.mitigations.map((m) => <li key={m}>{m}</li>)}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </article>
  );
};
