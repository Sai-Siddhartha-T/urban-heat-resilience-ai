import React, { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CircleMarker,
  GeoJSON,
  ImageOverlay,
  MapContainer,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";
import type { LatLngBoundsExpression } from "leaflet";
import 'leaflet/dist/leaflet.css';
import {TemperatureLegend,useRasterImage} from '../RasterImage';
import type {Observations} from '../../types/observations';
import { request } from "../../services/apiClient";

interface NeighborhoodCell {
  id: string;
  name: string;
  lat: number;
  lon: number;
  land_use: string;
  temperature_c: number | null;
  apparent_c: number | null;
  humidity_pct: number | null;
  wind_kmh: number | null;
  radiation_wm2: number | null;
  band: "cool" | "moderate" | "hot" | "extreme";
  is_hotspot: boolean;
  rank?: number;
}

interface LandsatRankedHotspot {
  rank: number;
  id: string;
  severity: "Extreme" | "High" | "Moderate";
  area_km2: number;
  mean_c: number;
  max_c: number;
  centroid: [number, number];
  geometry: GeoJSON.Geometry;
}

interface LandsatLayer {
  id: string;
  name: string;
  unit: string;
  bounds?: [number, number, number, number];
  raster: {
    shape: [number, number];
    values: (number | null)[][];
    bounds?: [number, number, number, number];
    min?: number | null;
    max?: number | null;
  };
}

interface ThermalMapResponse {
  city: string;
  state: string;
  zone: string;
  climate: string;
  center: { lat: number; lon: number };
  season: {
    season: string;
    label: string;
    mean_max_c: number | null;
    peak_c: number | null;
    mean_apparent_max_c?: number | null;
    days?: number;
    source: string;
  };
  season_delta_c: number;
  landsat: null | {
    available: boolean;
    municipal_source?: { roster?: string; field?: string; authority: string; area_km2: number; wards: number; sha256: string; url: string } | null;
    lst_overlay: Observations['lst_overlay'];
    product_id: string;
    period: string[];
    latest_valid_acquisition: string | null;
    scene_count: number;
    coverage_pct: number;
    statistics?: { mean?: number; min?: number; max?: number; count?: number };
    hotspot_threshold_c: number;
    hotspot_area_km2: number;
    total_hotspot_count: number;
    provenance?: {
      source?: string;
      retrieved_at?: string;
      observation_time?: string | string[] | null;
      resolution?: string;
      processing?: string;
      quality?: string;
    };
    limitations?: string[];
    layers: LandsatLayer[];
    history: { id: string; period: string[]; statistics?: { mean?: number }; coverage_pct?: number }[];
    ranked_hotspots: LandsatRankedHotspot[];
  };
  neighborhood_grid: NeighborhoodCell[];
  ranked_hotspots: NeighborhoodCell[];
  mean_temperature_c: number | null;
  retrieved_at: string;
}

interface PixelInspectResponse {
  city: string;
  latitude: number;
  longitude: number;
  acquisition_date: string | null;
  validity_status: string;
  landsat_pixel: null | {
    values: Record<string, number | string | null>;
  };
  source: string;
}

const BAND_COLORS: Record<string, string> = {
  cool: "#3b82f6",     // Blue
  moderate: "#eab308", // Yellow
  hot: "#f97316",      // Orange
  extreme: "#ef4444",  // Red
};

function MapEventsAndFly({
  flyTarget,
  onPickPoint,
}: {
  flyTarget: [number, number, number] | null;
  onPickPoint: (lat: number, lon: number) => void;
}) {
  const map = useMap();
  useMapEvents({
    click(e) {
      onPickPoint(e.latlng.lat, e.latlng.lng);
    },
  });
  useEffect(() => {
    if (flyTarget) {
      map.flyTo([flyTarget[0], flyTarget[1]], flyTarget[2], { duration: 0.7 });
    }
  }, [flyTarget, map]);
  return null;
}

export const ThermalIntelligenceMap: React.FC<{ city: string }> = ({ city }) => {
  const [season, setSeason] = useState<string>("latest");
  const [product, setProduct] = useState<string>("");
  const [activeLayer, setActiveLayer] = useState<string>("lst");
  const [basemap, setBasemap] = useState<"off" | "satellite" | "street">("off");
  const [showRasterOverlay, setShowRasterOverlay] = useState<boolean>(true);
  const [opacity, setOpacity] = useState<number>(1);
  const [showHotspotOutlines, setShowHotspotOutlines] = useState<boolean>(false);
  const [showAtmosphericMarkers, setShowAtmosphericMarkers] = useState<boolean>(false);
  const [pickedCoord, setPickedCoord] = useState<{ lat: number; lon: number } | null>(null);
  const [flyTarget, setFlyTarget] = useState<[number, number, number] | null>(null);

  const mapQuery = useQuery({
    queryKey: ["india-raster", city, product],
    queryFn: () => request<Pick<ThermalMapResponse,"city"|"landsat">>(
      `/india/city/observations?city=${encodeURIComponent(city)}${product ? '&product='+product : ''}`),
    staleTime: 120_000,
  });
  const weather = useQuery({
    queryKey: ["india-weather-map",city,season],
    queryFn: () => request<ThermalMapResponse>(
      `/india/city/thermal-map?city=${encodeURIComponent(city)}&season=${season}&include_raster=false`),
    staleTime:120_000,
  });
  const selectedProduct=mapQuery.data?.landsat?.product_id;
  const pixelQuery = useQuery({
    queryKey: ["india-city-pixel", city, pickedCoord?.lat, pickedCoord?.lon, selectedProduct],
    queryFn: () =>
      request<PixelInspectResponse>(
        `/india/city/pixel?city=${encodeURIComponent(city)}&lat=${pickedCoord!.lat}&lon=${pickedCoord!.lon}${
          selectedProduct ? `&product=${selectedProduct}` : ""
        }`,
      ),
    enabled: !!pickedCoord && !!selectedProduct,
  });

  const data = mapQuery.data;

  const landsatLayerObj = useMemo(() => {
    if (!data?.landsat?.layers?.length) return null;
    const direct = data.landsat.layers.find((l) => l.id === activeLayer);
    if (direct) return direct;
    if (activeLayer === "ndwi" || activeLayer === "land_cover") {
      return data.landsat.layers.find((l) => l.id === "lst") || data.landsat.layers[0];
    }
    return null;
  }, [data, activeLayer]);

  const source=data?.landsat?.municipal_source;
  const wards=useQuery<GeoJSON.FeatureCollection>({
    queryKey: ["ward-boundaries", source?.sha256],
    enabled: !!source,
    queryFn: async () => {
      const response=await fetch("/api/india/wards/"+source!.sha256);
      if (!response.ok) throw new Error("Ward layer unavailable");
      return response.json();
    },
    staleTime: Infinity,
  });
  const meta=data?.landsat?.lst_overlay;
  const rasterBounds = activeLayer==='lst'?meta?.bounds:landsatLayerObj?.bounds ?? landsatLayerObj?.raster?.bounds;

  const rasterUrl = useMemo(() => {
    if (!data?.landsat?.available || !landsatLayerObj || !rasterBounds || rasterBounds.length < 4) return null;
    const pid = product || data.landsat.product_id;
    return `/api/india/city/raster.png?city=${encodeURIComponent(data.city)}&band=${encodeURIComponent(activeLayer)}&product=${encodeURIComponent(pid)}`;
  }, [data, landsatLayerObj, rasterBounds, activeLayer, product]);

  const image=useRasterImage(showRasterOverlay?rasterUrl:null);
  const handleZoomTo = (lat: number, lon: number) => {
    setFlyTarget([lat, lon, 14]);
    setPickedCoord({ lat, lon });
  };

  return (
    <article className="card" data-testid="thermal-intelligence-map">
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "center" }}>
        <div>
          <h2>{city} · Thermal Intelligence Map (Satellite LST, Hotspots &amp; Raster Layers)</h2>
          <p className="muted">
            USGS Landsat 8/9 Collection 2 Level-2 · Median surface temperature on a 30 m grid. Thermal sampling is approximately 100 m.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
          <button
            type="button"
            onClick={() => setBasemap((b) => (b === "off" ? "satellite" : b === "satellite" ? "street" : "off"))}
            style={{ background: "#202A34", padding: "6px 10px", borderRadius: 6 }}
          >
            Background: {basemap === "off" ? "Off" : basemap === "satellite" ? "Satellite Imagery" : "Street / OSM"}
          </button>
          <label style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12 }}>
            <input type="checkbox" checked={showRasterOverlay} onChange={(e) => setShowRasterOverlay(e.target.checked)} />
            Satellite raster
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12 }}>
            <input type="checkbox" checked={showHotspotOutlines} onChange={(e) => setShowHotspotOutlines(e.target.checked)} />
            Hotspot outlines
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12 }}>
            <input type="checkbox" checked={showAtmosphericMarkers} onChange={(e) => setShowAtmosphericMarkers(e.target.checked)} />
            Weather overlay
          </label>
        </div>
      </div>

      {/* Layer, Historical Composite, Season & Opacity Controls */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, marginTop: 12, alignItems: "center" }}>
        <label style={{ fontSize: 12 }}>
          Satellite Layer{" "}
          <select value={activeLayer} onChange={(e) => {setActiveLayer(e.target.value);setFlyTarget(null);}} aria-label="Thermal map layer">
            <option value="lst">LST — Land Surface Temperature (°C)</option>
            <option value="ndvi">NDVI — Vegetation Index</option>
            <option value="ndbi">NDBI — Built-up Intensity</option>
            <option value="ndwi">WorldCover water proxy</option>
            <option value="land_cover">Land Cover Classification</option>
            <option value="hotspot_fraction">Hotspot Persistence</option>
          </select>
        </label>

        {data?.landsat?.history && data.landsat.history.length > 0 && (
          <label style={{ fontSize: 12 }}>
            Historical Landsat Composite{" "}
            <select
              value={product || data.landsat.product_id}
              onChange={(e) => {
                setProduct(e.target.value); setFlyTarget(null);
                setPickedCoord(null);
              }}
              aria-label="Landsat composite"
            >
              {data.landsat.history.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.period?.join(" → ")} ({h.coverage_pct?.toFixed(1) ?? "?"}% valid)
                </option>
              ))}
            </select>
          </label>
        )}

        <label style={{ fontSize: 12 }}>
          Weather archive (air only){" "}
          <select value={season} onChange={(e) => setSeason(e.target.value)} aria-label="Historical season selector">
            <option value="latest">Latest / Current</option>
            <option value="summer">Summer (Mar–May 2025)</option>
            <option value="monsoon">Monsoon (Jun–Sep 2025)</option>
            <option value="post_monsoon">Post-Monsoon (Oct–Nov 2025)</option>
            <option value="winter">Winter (Dec 2024–Feb 2025)</option>
          </select>
        </label>

        <label style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 6 }}>
          Opacity {Math.round(opacity * 100)}%
          <input
            type="range"
            min={0.2}
            max={1}
            step={0.05}
            value={opacity}
            onChange={(e) => setOpacity(Number(e.target.value))}
          />
        </label>
      </div>

      {/* Dynamic Per-Layer Legend */}
      <div
        data-testid="thermal-gradient-legend"
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: 14,
          alignItems: "center",
          marginTop: 10,
          padding: "8px 12px",
          background: "#10151C",
          borderRadius: 8,
          border: "1px solid #202A34",
          fontSize: 12,
        }}
      >
        {activeLayer === "land_cover" ? (
          <>
            <strong>ESA WorldCover 2021:</strong>
            {[
              ["Tree cover", "#006400"],
              ["Shrubland", "#ffbb22"],
              ["Grassland", "#ffff4c"],
              ["Cropland", "#f096ff"],
              ["Built-up", "#fa0000"],
              ["Bare / sparse", "#b4b4b4"],
              ["Water bodies", "#0064c8"],
            ].map(([lbl, col]) => (
              <span key={lbl} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <span style={{ width: 12, height: 12, borderRadius: 3, background: col, display: "inline-block" }} />
                {lbl}
              </span>
            ))}
          </>
        ) : activeLayer === "ndwi" ? (
          <>
            <strong>Surface Water &amp; Moisture (WorldCover Proxy):</strong>
            {[
              ["Permanent Water", "#0077ff"],
              ["Tree / Veg Moisture", "#14b8a6"],
              ["Cropland Moisture", "#38bdf8"],
              ["Impervious Dry", "#475569"],
            ].map(([lbl, col]) => (
              <span key={lbl} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <span style={{ width: 12, height: 12, borderRadius: 3, background: col, display: "inline-block" }} />
                {lbl}
              </span>
            ))}
          </>
        ) : activeLayer === "ndvi" ? (
          <>
            <strong>Vegetation (NDVI):</strong>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: "#b45a37", display: "inline-block" }} />
              Sparse / Built-up
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: "#23cd5a", display: "inline-block" }} />
              Dense Vegetation
            </span>
          </>
        ) : activeLayer === "ndbi" ? (
          <>
            <strong>Built-up Intensity (NDBI):</strong>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: "#465f82", display: "inline-block" }} />
              Non-built / Water
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: "#f04628", display: "inline-block" }} />
              Dense Impervious Core
            </span>
          </>
        ) : (
          activeLayer==='lst' && meta ? <TemperatureLegend meta={meta}/> : <strong>{activeLayer==='hotspot_fraction'?'Hotspot frequency · fraction':'LST unavailable'}</strong>
        )}
        {weather.data?.season?.mean_max_c != null && (
          <span className="muted" style={{ marginLeft: "auto" }}>
            {weather.data.season.label} (ERA5): Mean Max <strong>{weather.data.season.mean_max_c} °C</strong> · Peak <strong>{weather.data.season.peak_c} °C</strong>
          </span>
        )}
      </div>

      {/* Explicit Unavailable Notice when Landsat 30m raster is not cached or selected band is missing */}
      {data && !data.landsat?.available && (
        <div
          role="status"
          style={{
            marginTop: 10,
            padding: "10px 12px",
            borderRadius: 8,
            background: "rgba(199, 107, 61, 0.14)",
            border: "1px solid rgba(199, 107, 61, 0.45)",
            fontSize: 13,
          }}
        >
          <strong>Satellite Landsat 8/9 30m Raster Unavailable for {city}:</strong> No validated composite is available for this selection. Use{" "}
          <em>Acquire Live Landsat 8/9 (GEE)</em> below to ingest real satellite LST. Weather readings are not substituted for satellite LST.
        </div>
      )}
      {data?.landsat?.available && !landsatLayerObj && (
        <div
          role="status"
          style={{
            marginTop: 10,
            padding: "8px 12px",
            borderRadius: 8,
            background: "rgba(199, 107, 61, 0.12)",
            border: "1px solid rgba(199, 107, 61, 0.4)",
            fontSize: 12,
          }}
        >
          Layer <strong>{activeLayer.toUpperCase()}</strong> is not present in this cached Landsat GeoTIFF (available bands:{" "}
          {data.landsat.layers.map((l) => l.id.toUpperCase()).join(", ")}).
        </div>
      )}

      {mapQuery.isLoading && <p role="status" style={{ marginTop: 10 }}>Loading Thermal Intelligence Map for {city}…</p>}
      {mapQuery.isError && <p role="alert" style={{ marginTop: 10 }}>Map load error: {mapQuery.error.message}</p>}

      {data && (
        <>
          {!showRasterOverlay && <p role="status">Satellite raster is hidden.</p>}
          {image?.error && <p role="alert">{image.error}</p>}
          {rasterUrl && showRasterOverlay && !image && <p role="status">Loading cached observation pixels…</p>}
          {rasterBounds && image?.url && showRasterOverlay && <>
          {source ? <p><a href={source.url} target="_blank" rel="noreferrer">{source.authority}</a> · {source.wards} wards · {source.area_km2.toFixed(1)} km² combined footprint {source.roster && <> · <a href={source.roster} target="_blank" rel="noreferrer">Local ward records</a></>} {wards.isError && "· Ward outlines unavailable"}</p>
            : <p>Study area only · Municipal extent unverified</p>}
          <p className="muted">{data.landsat?.period.join(' – ')} · {data.landsat?.coverage_pct.toFixed(1)}% valid study area · 30 m grid · Click to inspect</p>
          {activeLayer==='lst' && data.landsat && data.landsat.coverage_pct<50 && <p role="status">Limited clear-sky coverage. Only colored pixels have valid observations.</p>}
          <div style={{ height: 460, marginTop: 10, borderRadius: 8, overflow: "hidden", border: "1px solid #202A34" }}>
            <MapContainer
              key={rasterUrl}
              bounds={[[rasterBounds[1],rasterBounds[0]],[rasterBounds[3],rasterBounds[2]]]}
              zoomSnap={0.25}
              maxZoom={19}
              style={{ height: "100%", width: "100%" }}
            >
              {basemap === "off" ? null : basemap === "satellite" ? (
                <TileLayer
                  attribution="Tiles &copy; Esri"
                  url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
                />
              ) : (
                <TileLayer
                  attribution="&copy; OpenStreetMap contributors"
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
              )}

              <MapEventsAndFly
                flyTarget={flyTarget}
                onPickPoint={(lat, lon) => setPickedCoord({ lat, lon })}
              />

              {/* Real 30m Landsat Raster Overlay */}
              {showRasterOverlay && rasterUrl && rasterBounds && rasterBounds.length >= 4 && (
                <ImageOverlay
                  url={image.url} className="native-raster"
                  bounds={[
                    [rasterBounds[1], rasterBounds[0]],
                    [rasterBounds[3], rasterBounds[2]],
                  ] as LatLngBoundsExpression}
                  opacity={opacity}
                />
              )}

              {source && wards.data && <GeoJSON key={source.sha256} data={wards.data}
                style={{color:"#93aabd", weight:1, opacity:0.75, fillOpacity:0}}
                onEachFeature={(feature, layer) => layer.bindTooltip("Ward "+String(feature.properties[source.field ?? "pro_ward_n"]))} />}
              {/* Landsat Detected Hotspot Polygons */}
              {showHotspotOutlines &&
                data.landsat?.ranked_hotspots?.map((h) => (
                  <GeoJSON
                    key={`${h.id}-${h.rank}`}
                    data={h.geometry}
                    style={{
                      color: h.severity === "Extreme" ? "#ef4444" : h.severity === "High" ? "#f97316" : "#eab308",
                      weight: 2,
                      fillColor: h.severity === "Extreme" ? "#ef4444" : "#f97316",
                      fillOpacity: 0,
                    }}
                    eventHandlers={{
                      click: () => handleZoomTo(h.centroid[0], h.centroid[1]),
                    }}
                  >
                    <Popup>
                      <strong>Hotspot Rank #{h.rank} ({h.id}) · {h.severity}</strong>
                      <br />
                      Max LST: {h.max_c.toFixed(2)} °C · Mean LST: {h.mean_c.toFixed(2)} °C
                      <br />
                      Area: {h.area_km2.toFixed(3)} km²
                    </Popup>
                  </GeoJSON>
                ))}

              {/* Optional Atmospheric 2m Weather Overlay (explicitly separate from satellite LST) */}
              {showAtmosphericMarkers &&
                (weather.data?.neighborhood_grid ?? []).map((cell) => (
                  <CircleMarker
                    key={cell.id}
                    center={[cell.lat, cell.lon]}
                    radius={7}
                    pathOptions={{ color: "#FCF4EA", fillColor: "#7FA3B8", fillOpacity: 0.85, weight: 1.5 }}
                  >
                    <Popup>
                      <strong>{cell.name} (Atmospheric 2m Weather)</strong>
                      <br />
                      2m Air Temp: {cell.temperature_c ?? "N/A"} °C (Not Satellite LST)
                      <br />
                      Humidity: {cell.humidity_pct ?? "N/A"}% · Wind: {cell.wind_kmh ?? "N/A"} km/h
                    </Popup>
                  </CircleMarker>
                ))}

              {pickedCoord && (
                <CircleMarker
                  center={[pickedCoord.lat, pickedCoord.lon]}
                  radius={6}
                  pathOptions={{ color: "#ffffff", fillColor: "#38bdf8", fillOpacity: 1, weight: 2 }}
                />
              )}
            </MapContainer>
          </div></>}

          {/* Satellite Pixel Inspector (Strictly Raster-Derived) */}
          <div
            data-testid="pixel-inspector-card"
            style={{
              marginTop: 12,
              padding: 12,
              background: "#10151C",
              borderRadius: 8,
              border: "1px solid #202A34",
            }}
          >
            <strong>Satellite Pixel Inspector</strong>{" "}
            {!pickedCoord && (
              <span className="muted">(Click any pixel inside the Landsat raster to inspect LST, NDVI, NDBI, acquisition date &amp; QA validity)</span>
            )}
            {pixelQuery.isError && <p role="alert">Pixel inspection unavailable.</p>}
            {pixelQuery.isFetching && <span className="muted"> · Reading native 30m raster pixel…</span>}
            {pixelQuery.data && (
              <div style={{ marginTop: 6, fontSize: 13 }}>
                <span>
                  Coord: <strong>{pixelQuery.data.latitude}, {pixelQuery.data.longitude}</strong>
                </span>{" "}
                ·{" "}
                <span>
                  Status: <strong>{pixelQuery.data.validity_status}</strong>
                </span>{" "}
                ·{" "}
                <span>
                  Acquisition: <strong>{pixelQuery.data.acquisition_date?.slice(0, 10) || "Unavailable"}</strong>
                </span>
                {pixelQuery.data.landsat_pixel?.values ? (
                  <div style={{ marginTop: 4, color: "#A1AE8D" }}>
                    LST: <strong>{typeof pixelQuery.data.landsat_pixel.values.lst === "number" ? `${pixelQuery.data.landsat_pixel.values.lst.toFixed(2)} °C` : "NoData / Masked"}</strong> ·{" "}
                    NDVI: <strong>{typeof pixelQuery.data.landsat_pixel.values.ndvi === "number" ? pixelQuery.data.landsat_pixel.values.ndvi.toFixed(3) : "Masked"}</strong> ·{" "}
                    NDBI: <strong>{typeof pixelQuery.data.landsat_pixel.values.ndbi === "number" ? pixelQuery.data.landsat_pixel.values.ndbi.toFixed(3) : "Masked"}</strong> ·{" "}
                    WorldCover water proxy: <strong>{pixelQuery.data.landsat_pixel.values.ndwi ?? "Unavailable"}</strong> ·{" "}
                    Land Cover: <strong>{pixelQuery.data.landsat_pixel.values.land_cover ?? "Unavailable"}</strong>
                  </div>
                ) : (
                  <div className="muted" style={{ marginTop: 4 }}>
                    {pixelQuery.data.source}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Satellite Data Provenance & Quality */}
          {data.landsat?.available && (
            <div
              data-testid="satellite-provenance-panel"
              style={{
                marginTop: 10,
                padding: 12,
                background: "#10151C",
                borderRadius: 8,
                border: "1px solid #202A34",
                fontSize: 12,
              }}
            >
              <strong>Satellite Data Provenance &amp; QA:</strong>{" "}
              {data.landsat.provenance?.source || "USGS Landsat 8/9 Collection 2 Level-2"} ·{" "}
              Resolution: <strong>{data.landsat.provenance?.resolution || "30 m"}</strong> ·{" "}
              Period: <strong>{data.landsat.period?.join(" to ")}</strong> ·{" "}
              Latest Acquisition: <strong>{data.landsat.latest_valid_acquisition?.slice(0, 10) || "N/A"}</strong> ·{" "}
              Scenes: <strong>{data.landsat.scene_count}</strong> ·{" "}
              Valid Pixel Coverage: <strong>{data.landsat.coverage_pct?.toFixed(2)}%</strong> ·{" "}
              QA Masking: <strong>{data.landsat.provenance?.quality || "QA_PIXEL + QA_RADSAT + ST_QA <= 2.0 K"}</strong>
            </div>
          )}

          {/* Ranked Satellite Hotspots Table (Consistent with Map Outlines) */}
          {data.landsat?.available && (
            <div className="observation-table" style={{ marginTop: 12 }}>
              <h3>
                {city} · Raster-Detected &amp; Ranked Heat Hotspots ({data.landsat.total_hotspot_count} connected regions ≥{" "}
                {data.landsat.hotspot_threshold_c.toFixed(2)} °C; showing top {data.landsat.ranked_hotspots.length})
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
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {data.landsat.ranked_hotspots.map((h) => (
                    <tr key={h.id}>
                      <td>#{h.rank}</td>
                      <td>{h.id}</td>
                      <td
                        style={{
                          color:
                            h.severity === "Extreme"
                              ? BAND_COLORS.extreme
                              : h.severity === "High"
                                ? BAND_COLORS.hot
                                : BAND_COLORS.moderate,
                          fontWeight: 700,
                        }}
                      >
                        {h.severity}
                      </td>
                      <td>{h.area_km2.toFixed(3)}</td>
                      <td>{h.mean_c.toFixed(2)} °C</td>
                      <td>{h.max_c.toFixed(2)} °C</td>
                      <td>
                        <button type="button" onClick={() => handleZoomTo(h.centroid[0], h.centroid[1])}>
                          Zoom
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Separate Atmospheric Monitoring Panel */}
          <div
            data-testid="atmospheric-monitoring-panel"
            style={{
              marginTop: 12,
              padding: 12,
              background: "#10151C",
              borderRadius: 8,
              border: "1px solid #202A34",
            }}
          >
            <h3 style={{ margin: 0 }}>Atmospheric 2m Weather Monitoring (Open-Meteo — Not Satellite LST)</h3>
            {weather.isError && <p>Weather unavailable. Satellite observations are independent.</p>}
            <div className="observation-table" style={{ marginTop: 8 }}>
              <table>
                <thead>
                  <tr>
                    <th>Sector</th>
                    <th>2m Air Temp</th>
                    <th>Apparent Temp</th>
                    <th>Humidity</th>
                    <th>Wind</th>
                    <th>Solar (W/m²)</th>
                  </tr>
                </thead>
                <tbody>
                  {(weather.data?.neighborhood_grid ?? []).slice(0, 5).map((cell) => (
                    <tr key={cell.id}>
                      <td>{cell.name}</td>
                      <td>{cell.temperature_c != null ? `${cell.temperature_c.toFixed(1)} °C` : "N/A"}</td>
                      <td>{cell.apparent_c != null ? `${cell.apparent_c.toFixed(1)} °C` : "N/A"}</td>
                      <td>{cell.humidity_pct != null ? `${cell.humidity_pct}%` : "N/A"}</td>
                      <td>{cell.wind_kmh != null ? `${cell.wind_kmh} km/h` : "N/A"}</td>
                      <td>{cell.radiation_wm2 != null ? `${cell.radiation_wm2}` : "N/A"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </article>
  );
};
