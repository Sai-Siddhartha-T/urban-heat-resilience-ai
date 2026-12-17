import type { RasterGrid } from './evidence';
import type { FeatureCollection, Geometry } from 'geojson';

export interface ObservationStats { min: number; max: number; mean: number; median: number; p90: number; count: number }
export interface Observations {
  lst_overlay: {bounds:[number,number,number,number]; width:number; height:number; source_crs:string; crs:string; unit:string; stops:[number,string][]};
  study?: import('../components/StudyPanel').Study | null;
  persistence?: {status:string; reason?:string; periods?:string[][]; eligible_pixels?:number; mean_hotspot_fraction?:number};
  city: string; product_id: string; asset_id: string; scope: string; kind: string;
  aoi: Geometry; period: string[]; scene_count: number; latest_valid_acquisition: string;
  provenance: Record<string, unknown>; methodology: Record<string, string>;
  statistics: ObservationStats; coverage_pct: number; hotspot_threshold_c: number; hotspot_area_km2: number;
  hotspots: FeatureCollection<Geometry, { id: number; area_km2: number; mean_c: number; max_c: number }>;
  drivers: { indicator: string; paired_pixels: number; pearson_r: number | null; hotspot_mean: number | null; other_mean: number | null }[];
  history: { id: string; period: string[]; statistics: ObservationStats | null; coverage_pct: number | null }[];
  layers: { id: string; name: string; unit: string; raster: RasterGrid }[];
  histogram: { low: number; high: number; count: number }[];
  blockers: Record<string, string>; limitations: string[];
}
export interface ObservedPoint { latitude: number; longitude: number; status: string; values: Record<string, number | null> }
