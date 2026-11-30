import { useEffect, useState } from "react";
import { api, type Flaky } from "../api";
export function EnterpriseOverview() {
  const [flaky,setFlaky] = useState<Flaky[]>([]);
  const [stats,setStats] = useState<Record<string,Record<string,number>>>({});
  const [error,setError] = useState("");
  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const [f,s] = await Promise.all([api.flaky(),api.enterprise()]);
        if (active) {setFlaky(f);setStats(s);setError("");}
      } catch {if (active) setError("Enterprise metrics unavailable");}
    };
    void refresh(); const timer = window.setInterval(refresh,10000);
    return () => {active=false;window.clearInterval(timer);};
  },[]);
  return <section className="panel enterprise-overview">
    <h2>Operational intelligence</h2>
    {error && <p role="alert">{error}</p>}
    <div className="enterprise-stats">{Object.entries(stats).map(([group,values]) =>
      <div key={group}><strong>{group}</strong><p>{Object.entries(values).map(([k,v])=>k+": "+v).join(" · ") || "No records"}</p></div>)}</div>
    <h3>Observed flaky tests · last 30 days</h3>
    {flaky.filter(f=>f.flaky_runs>0).length===0 ? <p>No fail-to-pass retries observed yet.</p> :
      <div className="flaky-list">{flaky.filter(f=>f.flaky_runs>0).map(f=><div key={f.repo+f.environment+f.test_key}>
        <strong>{f.test_name}</strong> · {f.repo} / {f.environment} · {f.flaky_runs}/{f.observed_runs} runs ({Math.round(f.rate*100)}%)
      </div>)}</div>}
  </section>;
}
