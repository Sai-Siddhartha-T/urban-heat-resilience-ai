import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";
import type { City, CityOverview, MLFeatureName, TreeSHAPExplanation, ZoneFeatureCollection, ZoneProperties } from "../types";
import { mlService } from "../services/mlService";
import { Card } from "../components/common/Card";
import { Notice } from "../components/common/Notice";
import { Pending } from "../components/common/Pending";
import { ZonePicker } from "../components/zone/ZonePicker";
import { ImportanceBarChart } from "../components/charts/ImportanceBarChart";
import HeatMap from "../components/HeatMap";
import { fmt } from "../lib/utils";

export interface ExplainPageProps {
  city: City | string;
  data: ZoneFeatureCollection;
  selected: ZoneProperties;
  onSelect: (zone: ZoneProperties) => void;
  overview: CityOverview;
}

export function ExplainPage({
  city,
  data,
  selected,
  onSelect,
  overview,
}: ExplainPageProps) {
  const [pdpFeature, setPdpFeature] = useState<string>("ndvi");

  const explanation = useQuery<TreeSHAPExplanation>({
    queryKey: ["explain", city, selected.id],
    queryFn: () => mlService.getExplanation(city as City, selected.id),
  });

  const drivers = useQuery({
    queryKey: ["xai-drivers", city, pdpFeature],
    queryFn: () => mlService.getDrivers(city as City, pdpFeature),
  });

  const pdpIceChartData = React.useMemo(() => {
    if (!drivers.data || drivers.data.pdp.length === 0) return [];
    const iceSamples = drivers.data.ice_samples || [];
    return drivers.data.pdp.map((pt, idx) => {
      const row: Record<string, number> = {
        value: pt.value,
        mean_prediction: pt.mean_prediction,
      };
      iceSamples.forEach((sample, sIdx) => {
        if (sample.predictions && idx < sample.predictions.length) {
          row[`ice_${sIdx}`] = sample.predictions[idx];
        }
      });
      return row;
    });
  }, [drivers.data]);

  return (
    <>
      <div className="section-toolbar">
        <p className="muted">
          Actual TreeSHAP values from the trained {overview.model.winner} model.
        </p>
        <ZonePicker data={data} selected={selected} onSelect={onSelect} />
      </div>

      <div className="two-columns">
        <Card
          title="Global feature importance"
          subtitle="Mean |SHAP| across the analysis grid · °C"
        >
          <ImportanceBarChart data={overview.importance} />
        </Card>

        <Card
          title="Why this zone?"
          subtitle={selected.name + " · Local contribution to predicted SUHII"}
        >
          {explanation.data ? (
            <>
              <ImportanceBarChart
                local
                data={Object.entries(explanation.data.contributions)
                  .map(([feature, importance]) => ({
                    feature: feature as MLFeatureName,
                    importance: Number(importance),
                  }))
                  .sort((a, b) => Math.abs(b.importance) - Math.abs(a.importance))
                  .slice(0, 7)}
              />
              <div className="equation">
                Base {fmt(explanation.data.base_value, 2)}°C + contributions ={" "}
                <strong>{fmt(explanation.data.prediction, 2)}°C</strong>
              </div>
            </>
          ) : explanation.isError ? (
            <Notice tone="warn">
              {explanation.error instanceof Error ? explanation.error.message : "Error computing SHAP values"}
            </Notice>
          ) : (
            <Pending message="Computing TreeSHAP local values…" />
          )}
        </Card>
      </div>

      <Card
        title="How vegetation's contribution varies"
        subtitle="Spatial SHAP: red increases, blue decreases the model prediction"
      >
        <HeatMap
          data={data}
          selected={selected.id}
          onSelect={onSelect}
          layer="shap_ndvi"
          onLayer={() => {}}
        />
      </Card>

      <div className="two-columns">
        <Card
          title="Partial Dependence (PDP) & ICE"
          subtitle="Marginal mean response (orange) & individual zone curves (non-causal)"
          actions={
            <select
              aria-label="Select PDP feature"
              value={pdpFeature}
              onChange={(e) => setPdpFeature(e.target.value)}
              className="px-2.5 py-1 text-xs rounded bg-[#10151C] border border-slate-700/50 text-[#FCF4EA]"
            >
              <option value="ndvi">Vegetation (NDVI)</option>
              <option value="ndbi">Built-Up (NDBI)</option>
              <option value="ndwi">Water/Moisture (NDWI)</option>
              <option value="building_density">Building Density</option>
            </select>
          }
        >
          {pdpIceChartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={pdpIceChartData} margin={{ top: 12, right: 20, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(146, 155, 166, 0.14)" />
                <XAxis
                  dataKey="value"
                  tick={{ fontSize: 11, fill: "#929BA6" }}
                  stroke="rgba(146, 155, 166, 0.24)"
                />
                <YAxis
                  domain={["auto", "auto"]}
                  unit="°C"
                  tick={{ fontSize: 11, fill: "#929BA6" }}
                  stroke="rgba(146, 155, 166, 0.24)"
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#151D26",
                    borderColor: "rgba(146, 155, 166, 0.24)",
                    borderRadius: 6,
                    color: "#FCF4EA",
                    fontSize: 12,
                  }}
                />
                {(drivers.data?.ice_samples || []).map((sample, sIdx) => (
                  <Line
                    key={sample.zone_id}
                    type="monotone"
                    dataKey={`ice_${sIdx}`}
                    name={`ICE: ${sample.name}`}
                    stroke="#7FA3B8"
                    strokeOpacity={0.35}
                    strokeWidth={1.2}
                    dot={false}
                  />
                ))}
                <Line
                  type="monotone"
                  dataKey="mean_prediction"
                  name="Mean PDP"
                  stroke="#C76B3D"
                  strokeWidth={2.5}
                  dot={{ r: 2.5, fill: "#C76B3D" }}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : drivers.isLoading ? (
            <Pending message="Computing Partial Dependence curve…" />
          ) : (
            <Notice tone="warn">Partial dependence data unavailable.</Notice>
          )}
        </Card>

        <Card
          title="Permutation Sensitivity"
          subtitle="Prediction RMSE shift (°C) when feature is shuffled"
        >
          {drivers.data && drivers.data.permutation_importance.length > 0 ? (
            <div className="space-y-2">
              {drivers.data.permutation_importance.slice(0, 6).map((item) => (
                <div
                  key={item.feature}
                  className="flex items-center justify-between px-3 py-2 rounded bg-[#10151C] border border-slate-700/40 text-xs"
                >
                  <span className="text-[#FCF4EA] font-medium">{item.feature_label}</span>
                  <span className="font-mono text-[#A1AE8D]">
                    +{fmt(item.permutation_rmse_shift, 3)}°C RMSE
                  </span>
                </div>
              ))}
            </div>
          ) : drivers.isLoading ? (
            <Pending message="Computing permutation sensitivity…" />
          ) : (
            <Notice tone="warn">Permutation sensitivity data unavailable.</Notice>
          )}
        </Card>
      </div>

      <Notice>
        SHAP and PDP explain associations learned by this model. Their values are never
        used as cooling coefficients in the intervention simulator.
      </Notice>
    </>
  );
}
