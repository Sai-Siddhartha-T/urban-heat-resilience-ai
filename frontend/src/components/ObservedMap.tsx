import React, { useMemo } from 'react';
import { MapContainer, ImageOverlay, GeoJSON, useMapEvents, CircleMarker, Popup } from 'react-leaflet';
import type { LatLngBoundsExpression } from 'leaflet';
import type { Observations, ObservedPoint } from '../types/observations';
import 'leaflet/dist/leaflet.css';
import {TemperatureLegend,useRasterImage} from './RasterImage';

export function rasterColor(value: number, layer: string, min: number, max: number) {
  const fraction = Math.max(0, Math.min(1, (value - min) / (max - min || 1)));
  return layer === 'ndvi' ? `hsl(${35 + fraction * 105},65%,45%)`
    : layer === 'ndbi' ? `hsl(${50 - fraction * 35},65%,50%)`
    : `hsl(${220 - fraction * 220},80%,52%)`;
}

function ClickLocation({ onPoint }: { onPoint: (lat: number, lon: number) => void }) {
  useMapEvents({ click: event => onPoint(event.latlng.lat, event.latlng.lng) });
  return null;
}

export function ObservedMap({ data, layerId, showHotspots, point, onPoint }: {
  data: Observations; layerId: string; showHotspots: boolean; point?: ObservedPoint;
  onPoint: (lat: number, lon: number) => void;
}) {
  const layer = data.layers.find(l => l.id === layerId) || data.layers[0];
  const grid = layer.raster;
  const values = grid.values.flat().filter((v): v is number => v !== null);
  const min = Math.min(...values), max = Math.max(...values);
  const lst=layer.id==='lst';
  const png=useRasterImage(lst?`/api/observations/lst.png?city=${encodeURIComponent(data.city)}&product=${data.product_id}`:null);
  const url = useMemo(() => {
    if(lst)return png?.url;
    const canvas = document.createElement('canvas');
    canvas.width = grid.shape[1]; canvas.height = grid.shape[0];
    const ctx = canvas.getContext('2d')!;
    grid.values.forEach((row, y) => row.forEach((value, x) => {
      if (value !== null) { ctx.fillStyle = rasterColor(value, layer.id, min, max); ctx.fillRect(x, y, 1, 1); }
    }));
    return canvas.toDataURL();
  }, [grid, layer.id, min, max,lst,png?.url]);
  const extent=lst?data.lst_overlay?.bounds:grid.bounds;
  if(lst && !url)return <p role={png?.error?'alert':'status'}>{png?.error||'Loading Landsat LST…'}</p>;
  if (!extent || (!lst && grid.crs !== 'EPSG:4326')) return <p>Geographic preview unavailable for this CRS.</p>;
  const [west, south, east, north] = extent;
  const bounds: LatLngBoundsExpression = [[south, west], [north, east]];
  return <>
    <MapContainer key={data.product_id} bounds={bounds} style={{ height: 460, width: '100%', background: '#17232d' }} scrollWheelZoom>
      <ImageOverlay key={layer.id} url={url!} bounds={bounds} opacity={1} className="native-raster" />
      <GeoJSON data={data.aoi} style={{ color: '#e2e8f0', weight: 1, fillOpacity: 0 }} interactive={false} />
      {showHotspots && <GeoJSON data={data.hotspots} style={{ color: '#fff', weight: 1, fillOpacity: 0 }}
        onEachFeature={(feature, polygon) => polygon.bindTooltip(`Observed hotspot ${feature.properties.id}: ${feature.properties.max_c.toFixed(1)} °C maximum; ${feature.properties.area_km2.toFixed(3)} km²`)} />}
      <ClickLocation onPoint={onPoint} />
      {point && <CircleMarker center={[point.latitude, point.longitude]} radius={6} pathOptions={{ color: '#fff' }}>
        <Popup>{point.values.lst === null ? 'NoData / masked pixel' : `${point.values.lst?.toFixed(2)} °C observed LST`}</Popup>
      </CircleMarker>}
    </MapContainer>
    {lst?<TemperatureLegend meta={data.lst_overlay}/>:<p className="muted">{layer.name}: {min.toFixed(2)}–{max.toFixed(2)} {layer.unit}. Transparent areas are NoData. Preview cells are averaged.</p>}
    <p className="muted">WGS84 extent: {south.toFixed(4)}–{north.toFixed(4)}° N, {west.toFixed(4)}–{east.toFixed(4)}° E. Pan, zoom and click to inspect.</p>
  </>;
}
