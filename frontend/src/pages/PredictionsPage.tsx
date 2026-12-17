import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import {
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from "recharts";
import type { City, CityOverview, ModelEvaluation, ZoneFeature, ZoneFeatureCollection } from "../types";
import { heatService } from "../services/heatService";
import { mlService } from "../services/mlService";
import { weatherService } from "../services/weatherService";
import { Card } from "../components/common/Card";
import { Badge } from "../components/common/Badge";
import { Button } from "../components/common/Button";
import { Notice } from "../components/common/Notice";
import { Pending } from "../components/common/Pending";
import { WeatherTimeSeriesChart } from "../components/charts/WeatherTimeSeriesChart";
import { fmt } from "../lib/utils";

export interface PredictionsPageProps {
  city: City | string;
  data: ZoneFeatureCollection;
  overview: CityOverview;
  notify: (message: string) => void;
  onOpenDataDialog?: () => void;
}

export function PredictionsPage({
  city,
  data,
  overview,
  notify,
  onOpenDataDialog,
}: PredictionsPageProps) {
  const client = useQueryClient();

  const series = useQuery({
    queryKey: ["series", city],
    queryFn: () => weatherService.getWeatherSeries(city),
  });

  const spatialStats = useQuery({
    queryKey: ["spatial-stats", city],
    queryFn: () => heatService.getSpatialStats(city),
  });

  const train = useMutation({
    mutationFn: () => mlService.trainModels(city as City),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["overview", city] });
      client.invalidateQueries({ queryKey: ["map", city] });
      client.invalidateQueries({ queryKey: ["spatial-stats", city] });
      notify("Models retrained and spatial evaluation updated.");
    },
  });

  const m = overview.model;
  const splitRecord = m.split as unknown as Record<string, number>;

  return (
    <>
      <div className="section-toolbar">
        <Notice>
          All metrics below are measured on held-out synthetic labels.
          Real-world validation is unavailable.
        </Notice>
        <Button onClick={() => train.mutate()} disabled={train.isPending}>
          <RefreshCw size={15} className={train.isPending ? "spin" : ""} />
          {train.isPending ? "Training…" : "Retrain models"}
        </Button>
      </div>

      {train.isError && (
        <Notice tone="warn">
          {train.error instanceof Error ? train.error.message : "Retraining failed."}
        </Notice>
      )}

      <div className="model-cards">
        {m.evaluations.map((v: ModelEvaluation) => (
          <Card
            key={v.model}
            title={v.model}
            actions={
              m.winner === v.model ? (
                <Badge tone="green">Selected</Badge>
              ) : (
                <Badge tone="neutral">Compared</Badge>
              )
            }
          >
            <div className="model-score">
              {fmt(v.test.r2, 3)}
              <span>R² on test zones</span>
            </div>
            <div className="model-stats">
              <div>
                <small>RMSE</small>
                <strong>{fmt(v.test.rmse, 3)}°C</strong>
              </div>
              <div>
                <small>MAE</small>
                <strong>{fmt(v.test.mae, 3)}°C</strong>
              </div>
              <div>
                <small>Validation RMSE</small>
                <strong>{fmt(v.validation.rmse, 3)}°C</strong>
              </div>
            </div>
          </Card>
        ))}
      </div>

      <div className="two-columns">
        <Card
          title="Observed label vs. prediction"
          subtitle="Spatial test partition only · synthetic SUHII"
        >
          <ResponsiveContainer width="100%" height={330}>
            <ScatterChart margin={{ top: 25, right: 30, bottom: 20, left: 15 }}>
              <CartesianGrid stroke="rgba(146, 155, 166, 0.14)" />
              <XAxis
                type="number"
                dataKey="observed_suhii"
                name="Observed SUHII"
                unit="°C"
                stroke="rgba(146, 155, 166, 0.24)"
                tick={{ fill: "#929BA6", fontSize: 11 }}
              />
              <YAxis
                type="number"
                dataKey="predicted_suhii"
                name="Prediction"
                unit="°C"
                stroke="rgba(146, 155, 166, 0.24)"
                tick={{ fill: "#929BA6", fontSize: 11 }}
              />
              <Tooltip
                cursor={{ strokeDasharray: "3 3", stroke: "#929BA6" }}
                contentStyle={{
                  backgroundColor: "#151D26",
                  borderColor: "rgba(146, 155, 166, 0.24)",
                  borderRadius: 6,
                  color: "#FCF4EA",
                  fontSize: 12,
                }}
              />
              <ReferenceLine
                segment={[
                  { x: 0, y: 0 },
                  { x: 7, y: 7 },
                ]}
                stroke="#929BA6"
                strokeDasharray="5 5"
              />
              <Scatter
                isAnimationActive={false}
                data={data.features
                  .filter((f: ZoneFeature) => f.properties.partition === "test")
                  .map((f: ZoneFeature) => f.properties)}
                fill="#A1AE8D"
              />
            </ScatterChart>
          </ResponsiveContainer>
        </Card>

        <Card
          title="A spatially separated evaluation"
          subtitle="Model selection uses validation data, not the test set."
        >
          <div className="split-graphic">
            {["training", "validation", "buffer", "test"].map((s, i) => (
              <div
                key={s}
                className={"split s" + i}
                style={{ flex: splitRecord[s] || 1 }}
              >
                <strong>{splitRecord[s] || 0}</strong>
                <span>{s}</span>
              </div>
            ))}
          </div>
          <div className="prose">
            <p>{m.split.method}</p>
            <p>
              <strong>Uncertainty:</strong> ±{fmt(m.interval, 2)}°C from the
              validation set's 90th-percentile absolute residual. This is an
              empirical band; real-world coverage is unknown.
            </p>
            <p>
              <strong>Surface-heat trend:</strong> unavailable. The sample has
              one observation period, so a SUHII trend is not shown.
            </p>
            <p>
              <strong>Model:</strong> {m.winner} selected by lowest validation
              RMSE. Target: urban surface temperature minus the configured rural
              surface-temperature reference.
            </p>
          </div>
        </Card>
      </div>

      {/* Spatial Hotspot Statistics & Clustering */}
      <div className="mt-6">
        {spatialStats.isLoading ? (
          <Pending message="Computing Getis-Ord Gi*, Local Moran's I, DBSCAN, and Isolation Forest…" />
        ) : spatialStats.isError ? (
          <Notice tone="warn">
            {spatialStats.error instanceof Error
              ? `Spatial hotspot statistics unavailable: ${spatialStats.error.message}`
              : "Spatial hotspot statistics unavailable."}
          </Notice>
        ) : spatialStats.data ? (
          <Card
            title="Spatial Hotspot Statistics & Anomaly Detection"
            subtitle="Getis-Ord Gi* significance, Local Moran's I (LISA), DBSCAN density clusters, and Isolation Forest"
          >
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-4">
              <div className="p-3 rounded-md bg-[#10151C] border border-slate-700/40">
                <div className="text-[11px] uppercase tracking-wider text-[#929BA6]">Gi* Hotspots (p≤0.05)</div>
                <div className="text-xl font-bold font-mono text-[#C76B3D] mt-1">
                  {spatialStats.data.summary.gi_hotspots_95}
                </div>
              </div>
              <div className="p-3 rounded-md bg-[#10151C] border border-slate-700/40">
                <div className="text-[11px] uppercase tracking-wider text-[#929BA6]">Gi* Coldspots (p≤0.05)</div>
                <div className="text-xl font-bold font-mono text-[#A1AE8D] mt-1">
                  {spatialStats.data.summary.gi_coldspots_95}
                </div>
              </div>
              <div className="p-3 rounded-md bg-[#10151C] border border-slate-700/40">
                <div className="text-[11px] uppercase tracking-wider text-[#929BA6]">LISA HH / Outliers</div>
                <div className="text-xl font-bold font-mono text-[#FCF4EA] mt-1">
                  {spatialStats.data.summary.lisa_hh} / {spatialStats.data.summary.lisa_outliers}
                </div>
              </div>
              <div className="p-3 rounded-md bg-[#10151C] border border-slate-700/40">
                <div className="text-[11px] uppercase tracking-wider text-[#929BA6]">DBSCAN Clusters</div>
                <div className="text-xl font-bold font-mono text-[#7FA3B8] mt-1">
                  {spatialStats.data.summary.dbscan_clusters}
                  <span className="text-xs text-[#929BA6] ml-1">
                    ({spatialStats.data.summary.dbscan_clustered_zones} zones)
                  </span>
                </div>
              </div>
              <div className="p-3 rounded-md bg-[#10151C] border border-slate-700/40">
                <div className="text-[11px] uppercase tracking-wider text-[#929BA6]">Thermal Anomalies</div>
                <div className="text-xl font-bold font-mono text-[#A83232] mt-1">
                  {spatialStats.data.summary.thermal_anomalies}
                </div>
              </div>
            </div>

            <div className="text-xs text-[#929BA6] mb-3 px-3 py-2 rounded bg-[#10151C] border border-slate-700/30">
              {spatialStats.data.dbscan_caveat}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-700/50 text-[#929BA6] uppercase">
                    <th className="py-2 pr-3">Zone</th>
                    <th className="py-2 pr-3">SUHII</th>
                    <th className="py-2 pr-3">Gi* z-score</th>
                    <th className="py-2 pr-3">Gi* Tier</th>
                    <th className="py-2 pr-3">LISA Cluster</th>
                    <th className="py-2 pr-3">DBSCAN</th>
                    <th className="py-2">Anomaly</th>
                  </tr>
                </thead>
                <tbody>
                  {[...spatialStats.data.zones]
                    .sort((a, b) => b.gi_z - a.gi_z)
                    .slice(0, 6)
                    .map((z) => (
                      <tr key={z.zone_id} className="border-b border-slate-800/60 text-[#FCF4EA]">
                        <td className="py-2 pr-3 font-medium">{z.name}</td>
                        <td className="py-2 pr-3 font-mono">+{fmt(z.predicted_suhii, 2)}°C</td>
                        <td className="py-2 pr-3 font-mono">{fmt(z.gi_z, 2)}</td>
                        <td className="py-2 pr-3">
                          <Badge tone={z.gi_classification.startsWith("hotspot") ? "red" : z.gi_classification.startsWith("coldspot") ? "green" : "neutral"}>
                            {z.gi_classification}
                          </Badge>
                        </td>
                        <td className="py-2 pr-3 font-mono">{z.lisa_cluster}</td>
                        <td className="py-2 pr-3 font-mono">{z.dbscan_cluster >= 0 ? `C${z.dbscan_cluster}` : "—"}</td>
                        <td className="py-2">{z.is_anomaly ? <Badge tone="red">Outlier</Badge> : "Normal"}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </Card>
        ) : null}
      </div>

      {/* Feature 5: Weather Time-Series Visualization */}
      <div className="mt-6">
        <WeatherTimeSeriesChart
          seriesData={series.data}
          isLoading={series.isLoading}
          onOpenDataDialog={onOpenDataDialog}
        />
      </div>
    </>
  );
}
