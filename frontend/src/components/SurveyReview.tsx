import React, {useState} from 'react';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {request} from '../services/apiClient';

type Inputs={city:string;product:string;slots:number;cooling:number;excluded:string[]};
type Review={id:string;status:string;revision:number;proposal:{inputs:Inputs;older:number;selected:{id:string;hypothetical_c:number}[]};history:{action:string;at:string;comment?:string}[]};

export function SurveyReview({inputs,valid,restore}:{inputs:Inputs;valid:boolean;restore:(p:Inputs)=>void}){
  const [comment,note]=useState('');
  const key=['survey-review',inputs.city,inputs.product];
  const cache=useQueryClient();
  const latest=useQuery({queryKey:key,queryFn:()=>request<Review|null>(`/reviews/latest?city=${inputs.city}&product=${inputs.product}`)});
  const r=latest.data;
  const change=useMutation({
    mutationFn:(decision:string)=>decision==='submit'?request<Review>('/reviews',inputs):
      request<Review>('/reviews/'+r!.id,{decision,expected_revision:r!.revision,comment,changes:decision==='modify'?inputs:undefined}),
    onSuccess:value=>{cache.setQueryData(key,value);note('')},
    onError:()=>{void latest.refetch()}
  });
  const disabled=change.isPending||latest.isFetching;
  const pending=r?.status==='pending';
  const saved=r?.proposal.inputs;
  const matches=!!saved && saved.slots===inputs.slots && saved.cooling===inputs.cooling && JSON.stringify(saved.excluded)===JSON.stringify(inputs.excluded);
  return <section className="survey-review"><h3>Field survey review</h3>
    {latest.isLoading && <p>Checking saved decisions…</p>}
    {latest.error && <p role="alert">{latest.error.message}</p>}
    {r && <><p role="status"><strong>{r.status.toUpperCase()}</strong> · Revision {r.revision} · {r.proposal.older.toLocaleString()} estimated residents aged 65+ · {r.proposal.inputs.cooling} °C hypothetical cooling</p>
      <p>Saved blocks · {r.proposal.selected.map(x=>x.id).join(', ')}</p>
      {!matches && <button disabled={disabled} onClick={()=>restore(r.proposal.inputs)}>Restore saved inputs</button>}
      <details><summary>Decision history</summary>{r.history.map((h,i)=><p key={i}>{new Date(h.at).toLocaleString()} · {h.action} {h.comment}</p>)}</details>
      {r.status==='approved' && <a download="field-survey.json" href={'data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify(r,null,2))}>Download reviewed shortlist</a>}
    </>}
    {pending?<><label>Reviewer note <input maxLength={750} value={comment} onChange={e=>note(e.target.value)}/></label>
      <button disabled={disabled||!valid||matches} onClick={()=>change.mutate('modify')}>Submit revision</button>
      <button disabled={disabled||!matches} onClick={()=>change.mutate('approve')}>Approve survey shortlist</button>
      <button disabled={disabled} onClick={()=>change.mutate('reject')}>Reject saved shortlist</button></>:
      <button disabled={disabled||!valid||latest.isError} onClick={()=>change.mutate('submit')}>Submit shortlist for review</button>}
    {change.error && <p role="alert">{change.error.message}</p>}
    <p className="muted">Shared workspace · Survey decisions only. No building work is authorized.</p>
  </section>;
}
