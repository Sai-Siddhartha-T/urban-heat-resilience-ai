import React, { useState } from 'react';

type Site = {id:string;lat:number;lon:number;residents:number;older:number;mean:number};
export type Study = {residents:number;exposed:number;older:number;sites:Site[];model:null|{
  window:string;train:number;test:number;mae:number;baseline:number;p90:number;forecast:number|null;shap:Record<string,number>
}};

export function StudyPanel({study:s,page,product}:{study:Study;page:string;product:string}) {
  const [slots,setSlots]=useState(3);
  const [delta,setDelta]=useState('');
  const [excluded,setExcluded]=useState<string[]>([]);
  const [approved,setApproved]=useState(false);
  const model=s.model;
  const selected=s.sites.filter(x=>!excluded.includes(x.id)).slice(0,slots);
  const valid=Number(delta)>0 && Number(delta)<=10;
  const plan=page==='optimizer'||page==='simulator';
  if (model && ['prediction','heat','explain'].includes(page)) return <article className="card">
    <h2>{model.window} · experimental seasonal model</h2>
    <p>{model.forecast===null?'2027 estimate withheld. The model did not beat the prior-year baseline.':`2027 study-area mean surface temperature estimate · ${model.forecast.toFixed(2)} °C`}</p>
    <p>Random forest trained on {model.train.toLocaleString()} pairs of successive Landsat seasons from 2021–2025 in the western 70%. The eastern 30% was reserved for testing against 2026 ({model.test.toLocaleString()} cells).</p>
    <p>Mean absolute error <strong>{model.mae.toFixed(2)} °C</strong> · Reusing 2025 {model.baseline.toFixed(2)} °C · 90th percentile absolute error {model.p90.toFixed(2)} °C</p>
    <h3>Mean absolute SHAP contributions</h3>
    {Object.entries(model.shap).map(([k,v])=><p key={k}>{k} · {v.toFixed(3)} °C</p>)}
    <p>Every fifth held-out cell, 90 m sampling. One test season. Associations cannot establish cooling effects. This analysis uses a separate seasonal series regardless of map dates.</p>
  </article>;
  if (!plan && page!=='risk') return null;
  return <article className="card"><h2>Population exposure screening</h2>
    <p><strong>{s.exposed.toLocaleString()}</strong> of {s.residents.toLocaleString()} estimated residents in covered cells overlap heat above the study threshold, including {s.older.toLocaleString()} aged 65+.</p>
    <p>WorldPop India 2020 age/sex grid · mean LST per population cell. Historical overlap only. Income, access to services and individual health risk are unknown.</p>
    {plan && <>
      <h3>Prioritize field surveys</h3>
      <p>Maximize estimated older residents covered by equal-cost visits to distinct 12 × 12 cell blocks. Only hot cells with at least 50% built cover in ESA WorldCover 2021 count. Coordinates are approximate block references. Verify land rights, water, suitability and current conditions on site.</p>
      <label>Visit capacity <input type="number" min="1" max="100" value={slots} onChange={e=>{setSlots(Math.min(100,Math.max(1,Math.floor(Number(e.target.value)))));setApproved(false)}}/></label>
      <label> Hypothetical uniform surface cooling (°C) <input type="number" min="0" step="0.1" max="10" value={delta} onChange={e=>{setDelta(e.target.value);setApproved(false)}}/></label>
      <p>Screened residents in selected cells · {selected.reduce((a,x)=>a+x.residents,0).toLocaleString()}. Cooling is a sensitivity input with no assumed intervention efficacy.</p>
      <div className="observation-table"><table><thead><tr><th>Block</th><th>Lat, lon</th><th>Age 65+</th><th>Current LST</th><th>Scenario LST</th><th>Review</th></tr></thead>
      <tbody>{selected.map(x=><tr key={x.id}><td>{x.id}</td><td>{x.lat}, {x.lon}</td><td>{x.older}</td><td>{x.mean.toFixed(2)} °C</td><td>{valid?(x.mean-Number(delta)).toFixed(2)+' °C':'Enter 0–10 °C'}</td><td><button onClick={()=>{setExcluded([...excluded,x.id]);setApproved(false)}}>Exclude</button></td></tr>)}</tbody></table></div>
      <button onClick={()=>{setExcluded([]);setApproved(false)}}>Reset exclusions</button>
      <button disabled={!selected.length||!valid} onClick={()=>setApproved(true)}>Approve survey shortlist</button>
      {approved && <a download="field-survey.json" href={'data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify({product,scope:'Survey only',hypotheticalCoolingC:Number(delta),selected,excluded},null,2))}>Download reviewed shortlist</a>}
    </>}
  </article>;
}
