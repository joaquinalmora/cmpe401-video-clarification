const allowed=(v,options)=>{if(!options.includes(v))throw new Error('Choose an answer, or Not sure.');return v;};
const time=v=>{const n=Date.parse(v);if(!Number.isFinite(n))throw new Error('Invalid timestamp.');return n;};
export function storageKey(data,mode){return `cmpe401-study:${data.run_id}:${data.revision}:${allowed(mode,['human','qa'])}`;}
export function startRecord(c,now,previous){
 time(now);
 if(previous){if(previous.case_id!==c.case_id||previous.status!=='started')throw new Error('This response is locked.');return {...previous,resume_count:previous.resume_count+1};}
 return {case_id:c.case_id,role:c.role,action:c.action,started_at:now,active_ms:0,resume_count:0,status:'started'};
}
export function tickRecord(r,delta){
 if(r.status!=='started'||!Number.isFinite(delta)||delta<0)throw new Error('Invalid timing update.');
 return {...r,active_ms:r.active_ms+delta};
}
export function finishRecord(r,choice,clarity,now,c){
 if(r.status!=='started'||r.case_id!==c.case_id)throw new Error('This response is locked.');
 if(time(now)<time(r.started_at)||r.active_ms>time(now)-time(r.started_at)+2000)throw new Error('Check the computer clock before saving.');
 return {...r,status:'completed',choice:allowed(choice,[...c.choices.map(x=>x.id),'neither','unsure']),
 clarity:allowed(clarity,['clear','unclear','unsure']),completed_at:now};
}
export function validateRecords(data,records){
 const ids=Object.keys(records);
 if(ids.some(id=>!data.cases.some(c=>c.case_id===id)))throw new Error('Saved data belongs to another review.');
 let unfinished=false;
 for(const c of data.cases){
  const r=records[c.case_id];
  if(!r){unfinished=true;continue;}
  if(unfinished||r.case_id!==c.case_id||r.role!==c.role||r.action!==c.action)throw new Error('Saved case order differs from this review.');
  if(!Number.isFinite(r.active_ms)||r.active_ms<0||!Number.isInteger(r.resume_count)||r.resume_count<0)throw new Error('Invalid saved timing.');
  time(r.started_at);
  if(r.status==='completed'){
   allowed(r.choice,[...c.choices.map(x=>x.id),'neither','unsure']);allowed(r.clarity,['clear','unclear','unsure']);
   if(time(r.completed_at)<time(r.started_at)||r.active_ms>time(r.completed_at)-time(r.started_at)+2000)throw new Error('Invalid saved completion time.');
  }else if(r.status==='started'){unfinished=true;}else throw new Error('Invalid saved status.');
 }
 return records;
}
export function exportAnswers(data,records,mode){
 allowed(mode,['human','qa']);validateRecords(data,records);
 const ordered=data.cases.filter(c=>records[c.case_id]).map(c=>records[c.case_id]);
 return {schema_version:1,run_id:data.run_id,revision:data.revision,
 label_source:mode==='qa'?'qa_synthetic':'human_manual_review',total_cases:data.cases.length,
 completed_count:ordered.filter(r=>r.status==='completed').length,
 timing_definition:'Visible, unpaused page time from Start to Save, including buffering; not attention. Background and explicit pauses excluded.',
 records:ordered};
}
