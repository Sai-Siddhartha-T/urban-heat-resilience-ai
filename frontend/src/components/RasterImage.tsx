import React, {useEffect,useState} from 'react';
import type {Observations} from '../types/observations';

type Layout=Observations['lst_overlay'];

export function useRasterImage(path:string|null) {
  const [image,setImage]=useState<{path:string;url?:string;error?:string}>();
  useEffect(()=>{
    if(!path)return;
    const controller=new AbortController();
    let url:string|undefined;
    const token=sessionStorage.getItem('heatwise-token');
    fetch(path,{signal:controller.signal,headers:token?{Authorization:'Bearer '+token}:{}})
      .then(async response=>{
        if(!response.ok || !response.headers.get('content-type')?.startsWith('image/png'))throw Error('Raster unavailable');
        const blob=await response.blob();
        if(controller.signal.aborted)return;
        url=URL.createObjectURL(blob);
        const img=new Image();
        img.src=url;
        await img.decode();
        if(!controller.signal.aborted)setImage({path,url});
      }).catch(()=>{if(!controller.signal.aborted)setImage({path,error:'The cached raster could not be displayed. No substitute layer is shown.'})});
    return ()=>{controller.abort();if(url)URL.revokeObjectURL(url);};
  },[path]);
  return image?.path===path?image:undefined;
}

export function TemperatureLegend({meta}:{meta:Layout}){
  const stops=meta.stops;
  const low=stops[0][0], high=stops[stops.length-1][0];
  const pos=(v:number)=>(v-low)*100/(high-low)+'%';
  return <div className="lst-scale" data-testid="lst-scale">
    <strong>Land surface temperature · {meta.unit}</strong>
    <div style={{height:12,borderRadius:4,margin:'9px 14px 26px',position:'relative',background:'linear-gradient(90deg,'+stops.map(([v,c])=>c+' '+pos(v)).join(',')+')'}}>
      {stops.map(([v])=><span key={v} style={{position:'absolute',top:14,left:pos(v),transform:'translateX(-50%)'}}>{v===low?'≤':v===high?'≥':''}{v}</span>)}
    </div>
    <span>Transparent = NoData · {meta.source_crs} → {meta.crs} · Nearest pixel</span>
  </div>
}
