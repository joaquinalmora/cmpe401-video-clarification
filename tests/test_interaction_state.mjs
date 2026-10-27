import test from 'node:test';
import assert from 'node:assert/strict';
import {recordFirst,recordChoice,exportAnswers,storageKey} from '../web/interaction/state.mjs';
const data={run_id:'fresh-retrieval-v1',revision:'abc',cases:[{case_id:'F01',choices:[{id:'A'},{id:'B'}]}]};
test('first judgment locks and ambiguous targets remain explicit',()=>{
 const first=recordFirst('F01',{target_clear:'unsure',top1:'no'},'t1');
 assert.throws(()=>recordFirst('F01',{target_clear:'yes',top1:'yes'},'t2',first));
 const r=recordChoice(first,'neither','t2',data.cases[0]);
 assert.equal(r.initial.target_clear,'unsure');assert.equal(r.choice,'neither');
 assert.throws(()=>recordChoice(first,'C','t2',data.cases[0]));
});
test('human and QA exports stay separate and incomplete cases are not scored',()=>{
 assert.notEqual(storageKey(data,'human'),storageKey(data,'qa'));
 assert.throws(()=>storageKey(data,'bad'));
 const first=recordFirst('F01',{target_clear:'yes',top1:'no'},'t1');
 const p=exportAnswers(data,{F01:first},'qa');
 assert.equal(p.label_source,'qa_synthetic');assert.equal(p.completed_count,0);
 assert.equal(exportAnswers(data,{F01:recordChoice(first,'B','t2',data.cases[0])},'human').completed_count,1);
 assert.throws(()=>exportAnswers(data,{wrong:first},'human'));
});
