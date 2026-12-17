import { request } from "./apiClient";
import type {
  City,
  CityCenter,
  HealthResponse,
  OverviewResponse,
  PredictionBatchResponse,
  PredictionResponse,
  ZoneFeatureCollection,
  ZoneProperties,
} from "../types";

export const heatService = {
  getHealth(): Promise<HealthResponse> {
    return request<HealthResponse>("/api/health");
  },

  getCities(): Promise<CityCenter[]> {
    return request<CityCenter[]>("/api/cities");
  },

  getOverview(city: City | string): Promise<OverviewResponse> {
    return request<OverviewResponse>(`/api/overview?city=${encodeURIComponent(city)}`);
  },

  getHeatMap(city: City | string): Promise<ZoneFeatureCollection> {
    return request<ZoneFeatureCollection>(`/api/heat/map?city=${encodeURIComponent(city)}`);
  },

  getHotspots(city: City | string): Promise<ZoneProperties[]> {
    return request<ZoneProperties[]>(`/api/heat/hotspots?city=${encodeURIComponent(city)}`);
  },

  getSpatialStats(city: City | string): Promise<{
    city: string;
    zone_count: number;
    summary: {
      gi_hotspots_95: number;
      gi_coldspots_95: number;
      lisa_hh: number;
      lisa_ll: number;
      lisa_outliers: number;
      dbscan_clusters: number;
      dbscan_clustered_zones: number;
      dbscan_eps_km: number;
      thermal_anomalies: number;
    };
    dbscan_caveat: string;
    zones: Array<{
      zone_id: string;
      name: string;
      predicted_suhii: number;
      gi_z: number;
      gi_p: number;
      gi_classification: string;
      lisa_i: number;
      lisa_z: number;
      lisa_p: number;
      lisa_cluster: string;
      dbscan_cluster: number;
      is_anomaly: boolean;
      anomaly_score: number;
    }>;
  }> {
    return request(`/api/heat/spatial-stats?city=${encodeURIComponent(city)}`);
  },

  predictZone(
    cityOrRequest: City | string | { city: City | string; zone_id?: string },
    zoneId?: string,
  ): Promise<PredictionResponse | PredictionBatchResponse> {
    const payload =
      typeof cityOrRequest === "string"
        ? { city: cityOrRequest, ...(zoneId ? { zone_id: zoneId } : {}) }
        : cityOrRequest;
    return request<PredictionResponse | PredictionBatchResponse>("/api/heat/predict", payload);
  },
};
