import { request } from "./apiClient";
import type {
  City,
  FeatureImportance,
  ModelSummary,
  TreeSHAPExplanation,
} from "../types";

export const mlService = {
  getModels(city: City | string): Promise<ModelSummary> {
    return request<ModelSummary>(`/api/models?city=${encodeURIComponent(city)}`);
  },

  trainModels(city: City | string): Promise<ModelSummary> {
    return request<ModelSummary>("/api/models/train", { city });
  },

  getExplanation(city: City | string, zoneId: string): Promise<TreeSHAPExplanation> {
    return request<TreeSHAPExplanation>("/api/xai/explain", {
      city,
      zone_id: zoneId,
    });
  },

  getFeatureImportance(city: City | string): Promise<FeatureImportance[]> {
    return request<FeatureImportance[]>(`/api/xai/importance?city=${encodeURIComponent(city)}`);
  },

  getDrivers(
    city: City | string,
    feature = "ndvi",
  ): Promise<{
    city: string;
    feature: string;
    feature_label: string;
    pdp: Array<{ value: number; mean_prediction: number; std_prediction: number }>;
    ice_samples: Array<{ zone_id: string; name: string; predictions: number[] }>;
    permutation_importance: Array<{
      feature: string;
      feature_label: string;
      permutation_rmse_shift: number;
    }>;
    note: string;
  }> {
    return request(
      `/api/xai/drivers?city=${encodeURIComponent(city)}&feature=${encodeURIComponent(feature)}`,
    );
  },
};
