import http from 'k6/http';
import {check,sleep} from 'k6';
export const options = {
  vus: Number(__ENV.VUS || 10),
  duration: __ENV.DURATION || '30s',
  thresholds: {http_req_failed:['rate<0.01'],http_req_duration:['p(95)<500'],checks:['rate>0.99']}
};
const base=__ENV.BASE_URL || 'http://localhost:8000';
const batch=__ENV.BATCH || String(Date.now());
export default function(){
  const id=batch+'-'+__VU+'-'+__ITER;
  const headers={'Content-Type':'application/json','Idempotency-Key':id};
  if(__ENV.API_KEY)headers['X-API-Key']=__ENV.API_KEY;
  const res=http.post(base+'/api/v1/failure-jobs',JSON.stringify({
    repo:'load-test',environment:'load',test_name:'inventory',suite:'load',run_id:id,
    evidence:{http_calls:[{url:'https://inventory.internal/inventory/123',status:503}]}
  }),{headers});
  check(res,{'accepted':r=>r.status===202});
  sleep(0.2);
}
