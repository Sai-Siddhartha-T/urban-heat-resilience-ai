import React, {useEffect, useRef, useState} from 'react';
import {ArrowLeft, ArrowRight, Maximize2, Minimize2} from 'lucide-react';
import type {Observations} from '../types/observations';
import {useQuery} from '@tanstack/react-query';
import {request} from '../services/apiClient';
import type {GeoJsonObject} from 'geojson';
import {GeoJSON, MapContainer} from 'react-leaflet';

export function Walkthrough({data:d}:{data:Observations}) {
  const [step,set]=useState(0);
  const [expanded,expand]=useState(false);
  const start=useRef(0);
  const canvas=useRef<HTMLCanvasElement>(null);
  const slides=[
    ['Surface heat',d.city+' in focus',d.statistics.mean.toFixed(1)+' °C','Mean surface temperature in the recorded study area.','lst'],
    ['Hotspots','Where heat gathers',d.hotspot_area_km2.toFixed(1)+' km²','Surface at least 2 °C above the study median. Pale cells mark hotspots.','lst'],
    ['Vegetation','The green layer','NDVI','Brighter green indicates a higher vegetation index.','ndvi'],
    ['Built landscape','Reading the urban fabric','NDBI','Brighter amber indicates a higher built-up index. Bare soil can look similar.','ndbi'],
  ].filter(row=>d.layers.some(l=>l.id===row[4]));
  const slide=slides[step];
  const move=(n:number)=>set(i=>(i+n+slides.length)%slides.length);
  useEffect(()=>{
    const grid=d.layers.find(l=>l.id===slide?.[4])?.raster;
    const c=canvas.current;
    if(!c||!grid)return;
    c.width=grid.shape[1];c.height=grid.shape[0];
    const ctx=c.getContext('2d')!;
    grid.values.forEach((row,y)=>row.forEach((v,x)=>{
      if(v===null)return;
      const t=Math.min(1,Math.max(0,step<2?(v-d.statistics.min)/(d.statistics.max-d.statistics.min||1):v+.5));
      ctx.fillStyle=step===1?(v>=d.hotspot_threshold_c?'#fff7bd':'#183448'):step===2?`hsl(157,58%,${9+t*72}%)`:step===3?`hsl(36,90%,${8+t*75}%)`:`hsl(${255-t*250},82%,${18+t*49}%)`;
      ctx.fillRect(x,y,1,1);
    }));
  },[d,step,slide?.[4]]);
  if(!slide)return null;
  return <section className={'walk'+(expanded?' wide':'')} aria-label="Study walkthrough" tabIndex={0}
    onKeyDown={e=>{if(e.key==='ArrowRight')move(1);if(e.key==='ArrowLeft')move(-1);if(e.key==='Escape')expand(false)}}
    onTouchStart={e=>start.current=e.touches[0].clientX}
    onTouchEnd={e=>{const dx=start.current-e.changedTouches[0].clientX;if(Math.abs(dx)>55)move(Math.sign(dx))}}>
    <canvas key={step} ref={canvas} aria-label={slide[0]+' raster preview'}/>
    <div className="walk-copy" key={slide[0]} aria-live="polite">
      <small>LANDSAT 8 + 9　 /　 0{step+1} OF 0{slides.length}</small>
      <h2>{slide[1]}</h2><strong>{slide[2]}</strong><p>{slide[3]}</p>
      <small>{d.period.join('   —   ')} · Core area</small>
    </div>
    <button className="expand-walk" aria-label={expanded?'Exit focus':'Focus view'} onClick={()=>expand(!expanded)}>{expanded?<Minimize2/>:<Maximize2/>}</button>
    <nav aria-label="Walkthrough slides"><button aria-label="Previous slide" onClick={()=>move(-1)}><ArrowLeft size={17}/></button>
      {slides.map(([title],i)=><button key={title} aria-label={title} aria-current={step===i?'step':undefined} onClick={()=>set(i)}>{title}</button>)}
      <button aria-label="Next slide" onClick={()=>move(1)}><ArrowRight size={17}/></button></nav>
  </section>
}

type Reference={roster:{title:string;url:string;sha256:string;records:{number:number;name:string;population?:number}[]};count:number;source:string;scope:string;outline:GeoJsonObject;rows:{name:string;mean:number;pixels:number;geometry:GeoJsonObject}[]};
export function WardPanel({data}:{data:Observations}) {
  const q=useQuery({queryKey:['ward-reference',data.city,data.product_id],queryFn:()=>request<Reference>(`/observations/wards?city=${data.city}&product=${data.product_id}`),staleTime:300000});
  const [index,select]=useState(0);
  const [search,filter]=useState('');
  const w=q.data;
  if(!w)return <p role="status">{q.isError?q.error.message:'Checking boundary sources…'}</p>;
  const row=w.rows[index];
  return <article className="card"><h2>Ward reference explorer</h2>
    <details className="roster"><summary>Published ward directory · {w.roster.records.length} entries</summary>
      <p><a target="_blank" rel="noreferrer" href={w.roster.url}>{w.roster.title}</a></p>
      <p>Historical records. Directory numbers are independent of the map below. {data.city==='Ahmedabad'?'Numbers indicate list order.':''}</p>
      {data.city==='Hyderabad'&&<p>The historical directory predates the <a href="https://www.ghmc.gov.in/quicklinks/Notification%20on%20delimitation%20300%20wards%20in%20GHMC.pdf" target="_blank" rel="noreferrer">300-ward notification</a> and <a href="https://cmc.telangana.gov.in/" target="_blank" rel="noreferrer">subsequent municipal reorganization</a>.</p>}
      <label>Find a listed ward <input type="search" value={search} onChange={e=>filter(e.target.value)}/></label>
      <div className="observation-table"><table><thead><tr><th>No.</th><th>Published name</th>{data.city==='Delhi'&&<th>Population in source</th>}</tr></thead>
      <tbody>{w.roster.records.filter(r=>(r.number+' '+r.name).toLowerCase().includes(search.trim().toLowerCase())).map(r=><tr key={r.number}><td>{r.number}</td><td>{r.name}</td>{r.population!==undefined&&<td>{r.population.toLocaleString()}</td>}</tr>)}</tbody></table></div>
      <small>Source SHA-256 · {w.roster.sha256}</small></details>
    <p>{w.rows.length} of {w.count} source features contain observed pixels. {w.scope}</p>
    {row && <div className="observation-columns"><div>
    <label>Reference ward <select value={index} onChange={e=>select(Number(e.target.value))}>{w.rows.map((r,i)=><option key={i} value={i}>{r.name}</option>)}</select></label>
    <p><strong>{row.mean.toFixed(2)} °C</strong> · Mean across {row.pixels.toLocaleString()} valid pixels in the intersection.</p>
    <p>Amber shows the sampled portion. The outline is a historical reference.</p></div>
    <MapContainer key={data.product_id} center={data.city==='Delhi'?[28.61,77.2]:data.city==='Hyderabad'?[17.39,78.49]:[23.02,72.57]} zoom={9} style={{height:270,background:'#102536',zIndex:0}} scrollWheelZoom={false}>
      <GeoJSON data={w.outline} style={{color:'#80bcc7',weight:1}}/><GeoJSON key={index} data={row.geometry} style={{color:'#ffb85a',fillOpacity:.75}}/>
    </MapContainer></div>}
    <a href={w.source} target="_blank" rel="noreferrer">DataMeet · {data.city==='Hyderabad'?'© OpenStreetMap contributors, ODbL':'CC BY-SA 2.5 India'}</a>
  </article>
}
