import {useEffect,useState} from "react";
import {api,type Enrichment,type Feedback} from "../api";
import type {Failure} from "../types";
export function EnterpriseDetail({failure}:{failure:Failure}) {
  const [result,setResult]=useState<Enrichment|null>(null);
  const [feedback,setFeedback]=useState<Feedback[]>([]);
  const [targets,setTargets]=useState<Record<string,boolean>>({});
  const [owner,setOwner]=useState("");
  const [note,setNote]=useState("");
  const [message,setMessage]=useState("");
  const [busy,setBusy]=useState(false);
  const id=failure.id, analysis=failure.analysis!;
  useEffect(()=>{
    let active=true;
    Promise.all([api.enrichment(id),api.feedback(id),api.integrations()]).then(([r,f,t])=>{
      if(active){setResult(r?.analysis_id===analysis.id?r:null);setFeedback(f);setTargets(t);}
    }).catch(()=>{if(active)setMessage("Unable to load additional insights");});
    return ()=>{active=false;};
  },[id,analysis.id]);
  async function action(fn:()=>Promise<void>){
    setBusy(true);setMessage("");
    try{await fn();}catch(e){setMessage(e instanceof Error?e.message:"Request failed");}finally{setBusy(false);}
  }
  function review(verdict:string) {
    void action(async()=>{
      await api.review(id,{analysis_id:analysis.id,verdict,owner:owner||undefined,note});
      setFeedback(await api.feedback(id));setMessage("Feedback recorded");setOwner("");setNote("");
    });
  }
  return <section className="detail-section enterprise-detail">
    <h3>AI enrichment</h3>
    <button className="secondary-button" disabled={busy} onClick={()=>void action(async()=>setResult(await api.enrich(id)))}>Run semantic search &amp; AI RCA</button>
    {result && <div>
      <p>Semantic: {result.semantic_status} · RCA: {result.rca_status}</p>
      {result.matches.map(m=><p key={m.incident_id}>{m.test_name} · cosine {m.similarity.toFixed(3)}<br/><small>{m.incident_id}</small></p>)}
      {result.rca?.claims.map((c,i)=><p key={i}>{c.hypothesis} [{c.evidence_ids.join(", ")}] · verify before acting</p>)}
      {Object.entries(result.evidence).map(([k,v])=><p key={k}><strong>{k}</strong>: {v}</p>)}
    </div>}
    <h3>Engineer feedback</h3>
    <input value={owner} onChange={e=>setOwner(e.target.value)} placeholder="Correct owner (optional)" maxLength={255}/>
    <textarea value={note} onChange={e=>setNote(e.target.value)} placeholder="Review note" maxLength={2000}/>
    <div className="enterprise-actions">
      <button disabled={busy} onClick={()=>review("accepted")}>Accept</button>
      <button disabled={busy||!owner.trim()} onClick={()=>review("corrected")}>Correct owner</button>
      <button disabled={busy} onClick={()=>review("rejected")}>Reject</button>
    </div>
    {feedback.slice(0,5).map(f=><p key={f.id}>{f.verdict} · {f.owner} {f.note}</p>)}
    <h3>Send to engineering tools</h3>
    <div className="enterprise-actions">{Object.entries(targets).map(([target,enabled])=>
      <button key={target} disabled={!enabled||busy} onClick={()=>{if(window.confirm("Send this incident to the configured "+target+" destination?"))void action(async()=>{const d=await api.deliver(id,target);setMessage(d.status+": "+(d.external_ref||"review delivery"));});}}>{target}</button>)}</div>
    {message && <p role="status">{message}</p>}
  </section>;
}
