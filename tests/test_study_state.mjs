import test from 'node:test';
import assert from 'node:assert/strict';
import {storageKey,startRecord,tickRecord,finishRecord,exportAnswers,validateRecords} from '../web/study/state.mjs';
const c={case_id:'S01',role:'study',action:'ask',choices:[{id:'A'},{id:'B'}]};
const data={schema_version:1,run_id:'human-comparison-v3',revision:'fixed',cases:[c]};
const t='2026-09-26T00:00:00Z', end='2026-09-26T00:00:20Z';
test('QA and actual answers have different durable storage identities',()=>{
 assert.notEqual(storageKey(data,'qa'),storageKey(data,'human'));
 assert.throws(()=>storageKey(data,'invalid'));
});
test('pause and reload retain active time; completion locks the response',()=>{
 let r=startRecord(c,t);r=tickRecord(r,1000);r=startRecord(c,end,r);
 assert.equal(r.active_ms,1000);assert.equal(r.resume_count,1);
 r=finishRecord(r,'B','clear',end,c);assert.equal(r.status,'completed');
 assert.throws(()=>finishRecord(r,'A','clear',end,c));
 assert.throws(()=>tickRecord(r,1000));
});
test('unknown responses, nonfinite time and reversed timestamps fail',()=>{
 const r=startRecord(c,t);
 for(const delta of [-1,NaN,Infinity])assert.throws(()=>tickRecord(r,delta));
 assert.throws(()=>finishRecord(r,'C','clear',end,c));
 assert.throws(()=>finishRecord(r,'A','clear','2025-01-01T00:00:00Z',c));
});
test('sequential practice gate and partial export preserve provenance',()=>{
 const p={...c,case_id:'P01',role:'practice',action:'answer',choices:[{id:'A'}]};
 const d={...data,cases:[p,c]};const records={S01:startRecord(c,t)};
 assert.throws(()=>validateRecords(d,records));
 const first=finishRecord(startRecord(p,t),'unsure','unsure',end,p);
 const saved={P01:first,S01:startRecord(c,end)};
 const exported=exportAnswers(d,saved,'qa');
 assert.equal(exported.completed_count,1);assert.equal(exported.label_source,'qa_synthetic');
 assert.equal(exported.records[1].status,'started');
});
