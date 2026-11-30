"""Authenticated PostgreSQL/pgvector integration smoke with local provider stub."""
import json
import uuid
from urllib.request import Request, urlopen
from urllib.error import HTTPError
BASE="http://localhost:8000"
RUN=uuid.uuid4().hex
KEYS={role:f"ci-{role}-key-not-for-production-000" for role in ("admin","analyst","ingest","viewer")}

def call(path,data=None,role="admin",expected=200,method=None):
    headers={"Content-Type":"application/json"}
    if role: headers["X-API-Key"]=KEYS[role]
    req=Request(BASE+path,data=json.dumps(data).encode() if data is not None else None,headers=headers,method=method)
    try:
        with urlopen(req,timeout=45) as res:
            assert res.status==expected,(path,res.status,expected)
            return json.load(res) if "json" in res.headers.get("Content-Type","") else res.read().decode()
    except HTTPError as exc:
        if exc.code!=expected:
            raise AssertionError((path,exc.code,exc.read().decode())) from exc
        return json.load(exc)

def incident(n):
    return call("/api/v1/failures",{"repo":"enterprise-smoke","environment":RUN,"test_name":"Inventory "+str(n),
        "suite":"checkout","run_id":RUN+str(n),"evidence":{"exception":"password=must-not-persist",
        "http_calls":[{"url":"https://inventory.internal/inventory/123?token=must-not-persist","status":503}]}},role="ingest",expected=201)

def main():
    call("/api/v1/stats",role=None,expected=401)
    call("/api/v1/stats",role="ingest",expected=403)
    call("/api/v1/stats",role="viewer")
    for retry,status in [(0,"failed"),(1,"passed"),(1,"passed")]:
        call("/api/v1/executions",{"repo":"enterprise-smoke","environment":RUN,"run_id":RUN,
            "test_key":"inventory-test","test_name":"Inventory","retry":retry,"status":status},role="ingest",expected=202)
    rows=call("/api/v1/flakiness",role="viewer")
    row=next(r for r in rows if r["environment"]==RUN)
    assert row["observed_runs"]==1 and row["flaky_runs"]==1 and row["rate"]==1
    first=incident(1)
    assert "must-not-persist" not in str(first)
    one="/api/v1/failures/"+first["id"]
    call(one+"/enrich",{},role="viewer",expected=403)
    a=call(one+"/enrich",{},role="analyst")
    assert a["semantic_status"]=="completed" and a["rca_status"]=="completed",a
    assert a["rca"]["claims"][0]["evidence_ids"]==["E1"]
    second=incident(2)
    two="/api/v1/failures/"+second["id"]
    a=call(two+"/enrich",{},role="analyst")
    assert a["matches"][0]["incident_id"]==first["id"] and a["matches"][0]["similarity"]>0.99,a
    for record in (first,second):
        call("/api/v1/failures/"+record["id"]+"/feedback",{"analysis_id":record["analysis"]["id"],"verdict":"corrected","owner":"Reviewed Inventory"},role="analyst",expected=201)
    third=incident(3)
    assert third["analysis"]["recommended_owner"]=="Reviewed Inventory",third
    call(one+"/deliver/slack",{},role="analyst",expected=403)
    for target in ("slack","jira"):
        sent=call(one+"/deliver/"+target,{})
        assert sent["status"]=="sent" and not sent["reused"],sent
        assert call(one+"/deliver/"+target,{})["reused"]
    assert "fi_analysis_jobs" in call("/metrics",role="viewer")
    print("PASS: RBAC, redaction, execution deduplication, flakiness, pgvector, cited RCA, feedback learning, mock delivery deduplication, metrics")

if __name__=="__main__":main()
