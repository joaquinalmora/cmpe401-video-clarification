import test from 'node:test';
import assert from 'node:assert/strict';
import {storageKey, recordInitial, recordQuestion, exportReview} from '../web/clarification/state.mjs';
const data = {set_id:'test',revision:'rev1',cases:[{id:'C01',source_video_id:'source',source_qid:1}]};
const first = {matches:'both',action:'ask',preview_clicked:['A','B']};
const second = {target_matches:'B',helpfulness:'yes',question_grounded:'yes',notes:'Looks useful'};
test('QA entries use separate storage and explicit export provenance',()=>{
 assert.notEqual(storageKey(data,'qa'),storageKey(data,'human'));
 const record=recordQuestion(recordInitial('C01',first,'time1'),second,'time2');
 assert.equal(exportReview(data,{C01:record},'qa').label_source,'qa_synthetic');
 assert.equal(exportReview(data,{C01:record},'human').label_source,'human_manual_review');
});
test('the question cannot be scored without a saved first impression',()=>{
 assert.throws(()=>recordQuestion({case_id:'C01'},second,'time2'));
});
test('first impression stays immutable after the question is revealed',()=>{
 const record=recordInitial('C01',first,'time1');
 assert.throws(()=>recordInitial('C01',{...first,matches:'A'},'later',record));
 const complete=recordQuestion(record,second,'time2');
 assert.deepEqual(complete.initial,record.initial);
 assert.equal(complete.initial_saved_at,'time1');
 assert.equal(complete.completed_at,'time2');
});
test('export distinguishes partial work and rejects unknown cases',()=>{
 const draft=recordInitial('C01',first,'time1');
 const payload=exportReview(data,{C01:draft},'human');
 assert.equal(payload.completed_count,0); assert.equal(payload.records.length,1);
 assert.throws(()=>exportReview(data,{other:draft},'human'));
});
test('invalid values and modes do not become research labels',()=>{
 assert.throws(()=>recordInitial('C01',{...first,matches:'made-up'},'time1'));
 assert.throws(()=>recordQuestion(recordInitial('C01',first,'time1'),{...second,helpfulness:''},'time2'));
 assert.throws(()=>storageKey(data,'unknown'));
});

test('practice answers cannot enter retry labels or counts',()=>{
 const retry={...data,set_id:'retry-v2',cases:[
  {id:'P01',role:'practice',source_video_id:'practice',source_qid:2},...data.cases]};
 const practice=recordQuestion(recordInitial('P01',first,'time1'),second,'time2');
 const record=recordQuestion(recordInitial('C01',first,'time1'),second,'time2');
 const result=exportReview(retry,{P01:practice,C01:record},'human');
 assert.equal(result.total_cases,1); assert.equal(result.completed_count,1);
 assert.deepEqual(result.records.map(r=>r.case_id),['C01']);
 assert.deepEqual(result.practice_records.map(r=>r.case_id),['P01']);
 assert.equal(result.practice_completed_count,1);
 assert.notEqual(storageKey(retry,'human'),storageKey(data,'human'));
 assert.equal(exportReview(retry,{P01:practice},'human').completed_count,0);
});
test('review waits for practice, while an old set remains accessible',async()=>{
 const {canOpenCase}=await import('../web/clarification/state.mjs');
 const retry={...data,cases:[{id:'P01',role:'practice'},...data.cases]};
 assert.equal(canOpenCase(retry,{},'C01'),false);
 assert.equal(canOpenCase(retry,{},'P01'),true);
 const partial=recordInitial('P01',first,'time1');
 assert.equal(canOpenCase(retry,{P01:partial},'C01'),false);
 assert.equal(canOpenCase(retry,{P01:recordQuestion(partial,second,'time2')},'C01'),true);
 assert.equal(canOpenCase(data,{},'C01'),true);
});
