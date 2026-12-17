import { StudyPanel } from '../components/StudyPanel';
import React, { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import type { City, WorkspaceResponse } from '../types';
import type { Observations, ObservedPoint } from '../types/observations';
import { request } from '../services/apiClient';
import { ObservedMap } from '../components/ObservedMap';
import { EvidenceWorkspacePage } from './EvidenceWorkspacePage';
import { MitigationSimulator3D } from '../components/simulation/MitigationSimulator3D';
import { IndiaRegionsPanel } from '../components/india/IndiaRegionsPanel';

const Tour = React.lazy(() => import('../components/Walkthrough').then(m=>({default:m.Walkthrough})));
const WardPanel = React.lazy(() => import('../components/Walkthrough').then(m=>({default:m.WardPanel})));
const number = (v: number | null | undefined, digits = 2) => v == null ? 'Unavailable' : v.toFixed(digits);
const titles: Record<string, string> = { overview: 'Observed urban heat', map: 'Thermal map', compare: 'Historical composites',
  environmental: 'Environmental drivers', explain: 'Heat explanations', prediction: 'Heat prediction', heat: 'Heat prediction',
  risk: 'Heat risk', simulator: 'Mitigation scenarios', optimizer: 'Intervention optimization', assistant: 'Analysis assistant', reports: 'Observed heat report' };

export function ObservedAnalysisPage({ city, page, workspace, onOpenData, onSelectCity }: {
  city: City; page: string; workspace?: WorkspaceResponse; onOpenData: () => void; onSelectCity?: (city: City) => void;
}) {
  const [product, setProduct] = useState('');
  const [layer, setLayer] = useState('lst');
  const [hotspots, setHotspots] = useState(true);
  const [location, setLocation] = useState<{ latitude: number; longitude: number }>();
  const query = useQuery({ queryKey: ['observations', city, product], queryFn: () => request<Observations>(`/observations?city=${city}${product ? `&product=${product}` : ''}`),
    enabled: workspace?.analysis.status === 'available', staleTime: 60000 });
  const data = query.data;
  const point = useQuery({ queryKey: ['observed-point', city, data?.product_id, location],
    queryFn: () => request<ObservedPoint>(`/observations/point?city=${city}&product=${data!.product_id}&latitude=${location!.latitude}&longitude=${location!.longitude}`),
    enabled: !!data && !!location });
  const report = useMutation({ mutationFn: async () => {
    const result = await request<{report:string}>(`/observations/report?city=${city}&product=${data!.product_id}`);
    const url = URL.createObjectURL(new Blob([result.report], {type:'text/markdown;charset=utf-8'}));
    const link = document.createElement('a');
    link.href = url; link.download = `heatwise-${city}-${data!.product_id.slice(0,8)}.md`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } });
  const exportReport = () => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob); const link = document.createElement('a');
    link.href = url; link.download = `heatwise-${city}-observed-analysis.json`; link.click(); URL.revokeObjectURL(url);
  };
  const blocker = data?.blockers[page === 'heat' ? 'prediction' : page];
  return <section className="observed-analysis">
    <header><p className="muted">{city} · Historical satellite observations</p><h1>{titles[page] || 'Observed urban heat'}</h1>
      <p>Explore acquired surface-temperature patterns within the recorded AOI.</p></header>
    {!workspace ? <p role="status">Checking observation availability…</p> : workspace.analysis.status !== 'available' ?
      <article className="card"><h2>No verified observations for {city}</h2><p>{workspace.analysis.reason}</p>
        <p>This page needs real observations and its required analytical inputs. No substitute results are shown.</p><button onClick={onOpenData}>Acquire data</button></article> : null}
    {query.isLoading && <p role="status">Analyzing cached QA-masked rasters…</p>}
    {query.isError && <p role="alert">{query.error.message}</p>}
    {data && <>
      <React.Suspense fallback={<p>Preparing study layers…</p>}>
        {page==='overview' && <Tour key={data.product_id} data={data}/>}
        {page==='map' && <WardPanel key={data.product_id} data={data}/>}
      </React.Suspense>
      {page === 'assistant' && <EvidenceAssistant key={data.product_id} data={data} />}
      {page === 'overview' && <IndiaRegionsPanel onSelectCity={onSelectCity} />}
      {(page === 'simulator' || page === 'optimizer') && <MitigationSimulator3D city={city} baselineLstC={data.statistics.mean ?? 43.5} />}
      {data.study && <StudyPanel city={city} key={data.product_id+page} study={data.study} page={page} product={data.product_id} />}
      {blocker && <article className="card" role="status"><h2>This capability is unavailable</h2><p>{blocker}</p></article>}
      <div className="observation-controls">
        <label>Observation / composite period <select value={data.product_id} onChange={e => { setProduct(e.target.value); setLocation(undefined); }}>
          {data.history.map(h => <option key={h.id} value={h.id}>{h.period?.join(' → ')}</option>)}
        </select></label>
        <label>Map layer <select value={layer} onChange={e => setLayer(e.target.value)}>
          {data.layers.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
        </select></label>
        <label><input type="checkbox" checked={hotspots} onChange={e => setHotspots(e.target.checked)} /> Observed hotspot outlines</label>
      </div>
      <p>{data.scope} · {data.period?.join(' to ')} · {data.scene_count} catalog scenes. Latest valid acquisition: {data.latest_valid_acquisition?.slice(0, 10) || 'Unavailable'}. Composite dates are not selectable individual scenes.</p>
      <div className="observation-metrics">{[
        ['Mean surface temperature', `${number(data.statistics.mean)} °C`], ['Range', `${number(data.statistics.min)}–${number(data.statistics.max)} °C`],
        ['Valid AOI pixel coverage', `${number(data.coverage_pct)}%`], ['Observed hotspot area', `${number(data.hotspot_area_km2)} km²`],
      ].map(([label, value]) => <article className="card" key={label}><p className="muted">{label}</p><strong>{value}</strong></article>)}</div>
      <article className="card"><h2>Observed thermal patterns</h2><ObservedMap data={data} layerId={layer} showHotspots={hotspots} point={point.data}
        onPoint={(latitude, longitude) => setLocation({ latitude, longitude })} />
        {point.isFetching && <p role="status">Inspecting native pixel…</p>}
        {point.isError && <p role="alert">{point.error.message}</p>}
        {point.data && <div aria-live="polite"><h3>Selected location · {point.data.latitude.toFixed(5)}, {point.data.longitude.toFixed(5)}</h3>
          <p>{Object.entries(point.data.values).map(([key, value]) => `${key.toUpperCase()}: ${value === null ? 'NoData / masked' : number(value)+(key==='lst'?' °C':'')}`).join(' · ')}</p></div>}
      </article>
      <div className="observation-columns">
        <article className="card"><h2>Hotspot distribution</h2><p>{data.hotspots.features.length} connected regions ≥ {number(data.hotspot_threshold_c)} °C (AOI median + 2°C).</p>
          <p>{data.persistence?.status === 'available' ? <>Mean hotspot frequency {number(100*data.persistence.mean_hotspot_fraction!)}% across {data.persistence.eligible_pixels?.toLocaleString()} eligible pixels. At least two observations per period and two eligible periods per pixel. Equally weighted windows of unequal duration cover {data.persistence.periods?.map(p=>p.join(' to ')).join(', ')}. This layer spans all listed periods.</> : data.persistence?.reason}</p>
          <div className="observation-table"><table><thead><tr><th>Region</th><th>Area km²</th><th>Mean °C</th><th>Max °C</th></tr></thead><tbody>
            {data.hotspots.features.slice(0, 20).map(f => <tr key={f.properties.id}><td>{f.properties.id}</td><td>{number(f.properties.area_km2, 3)}</td><td>{number(f.properties.mean_c)}</td><td>{number(f.properties.max_c)}</td></tr>)}
          </tbody></table></div><p className="muted">Top 20 by maximum temperature; all regions are mapped and included in the export.</p>
        </article>
        <article className="card"><h2>Temperature distribution</h2>{data.histogram.map(bin => <div key={bin.low} className="histogram-row">
          <span>{number(bin.low, 1)}–{number(bin.high, 1)}°C</span><meter min={0} max={data.statistics.count} value={bin.count} /><span>{bin.count}</span>
        </div>)}<h2>Environmental associations</h2><p>Co-located native pixels; descriptive association, not SHAP or causation.</p>
          {data.drivers.map(d => <p key={d.indicator}><strong>{d.indicator.toUpperCase()}</strong> · Pearson r {number(d.pearson_r, 3)} · {d.paired_pixels.toLocaleString()} paired pixels.<br />Mean index in hotspots {number(d.hotspot_mean, 3)}; elsewhere {number(d.other_mean, 3)}.</p>)}
          <p className="muted">NDWI, classified land cover and co-temporal weather are not supplied by these cached rasters.</p>
        </article>
      </div>
      <article className="card"><h2>Historical comparison</h2><p>Compare available composites for the same AOI. These windows overlap and have unequal clear-sky sampling; differences are not a climate trend.</p>
        <div className="observation-table"><table><thead><tr><th>Composite period</th><th>Mean LST °C</th><th>Valid coverage</th><th>Explore</th></tr></thead><tbody>
          {data.history.map(h => <tr key={h.id}><td>{h.period?.join(' → ')}</td><td>{number(h.statistics?.mean)}</td><td>{number(h.coverage_pct)}%</td><td><button disabled={h.id === data.product_id} onClick={() => { setProduct(h.id); setLocation(undefined); }}>View composite</button></td></tr>)}
        </tbody></table></div>
      </article>
      <article className="card"><h2>Methodology and next decisions</h2><ul>{data.limitations.map(text => <li key={text}>{text}</li>)}</ul>
        <p>Next step: verify land-use suitability and exposure within this AOI before selecting interventions. No citywide priorities, predicted cooling or risk class can be inferred from LST alone.</p>
        <button disabled={report.isPending} onClick={() => report.mutate()}>Download study report (.md)</button>
        {report.isError && <p role="alert">{report.error.message}</p>}
        <button onClick={exportReport}>Download observed analysis JSON</button>
        <details><summary>Processing methodology and source provenance</summary><pre>{JSON.stringify({ methodology: data.methodology, provenance: data.provenance }, null, 2)}</pre></details>
      </article>
    </>}
    {workspace && <details><summary>Evidence workspace · sources and acquisition provenance</summary><EvidenceWorkspacePage city={city} workspace={workspace} /></details>}
  </section>;
}

function EvidenceAssistant({ data }: { data: Observations }) {
  const [question, setQuestion] = useState('');
  const [remote, setRemote] = useState(false);
  const ask = useMutation({ mutationFn: () => request<{answer:string; agent:string; provider:string; asset:string}>('/observations/ask',
    { city:data.city, product:data.product_id, question:question.trim(), provider:remote ? 'nugen' : 'local' }) });
  return <article className="card"><h2>Ask about this composite</h2>
    <form onSubmit={e => { e.preventDefault(); if (question.trim()) ask.mutate(); }}>
      <label>Question <input required maxLength={500} placeholder="How large are the hotspots?" value={question}
        onChange={e => setQuestion(e.target.value)} /></label>
      <label><input type="checkbox" checked={remote} onChange={e => setRemote(e.target.checked)} />
        Send unrecognized questions to Nugen for topic matching</label>
      <button disabled={!question.trim() || ask.isPending}>Ask</button>
    </form>
    {ask.isError && <p role="alert">{ask.error.message}</p>}
    {ask.data && <div role="status"><p>{ask.data.answer}</p><small>{ask.data.agent} · {ask.data.provider} · {data.period.join(' – ')} · {ask.data.asset}</small></div>}
  </article>;
}
