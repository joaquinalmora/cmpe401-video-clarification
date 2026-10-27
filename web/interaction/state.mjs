const allowed=(value,options)=>{if(!options.includes(value))throw new Error('Choose an answer, or Not sure.');return value;};
export function storageKey(data,mode){return `cmpe401-interaction:${data.run_id}:${data.revision}:${allowed(mode,['human','qa'])}`;}
export function recordFirst(id,values,time,previous){
 if(previous?.initial)throw new Error('The first judgment is locked after alternatives are shown.');
 return {case_id:id,initial_saved_at:time,initial:{target_clear:allowed(values.target_clear,['yes','no','unsure']),top1:allowed(values.top1,['yes','partial','no','unsure'])}};
}
export function recordChoice(previous,choice,time,caseData){
 if(!previous?.initial || previous.case_id!==caseData.case_id)throw new Error('Save the first judgment first.');
 return {...previous,choice:allowed(choice,[...caseData.choices.map(c=>c.id),'neither','unsure']),completed_at:time};
}
export function exportAnswers(data,records,mode){
 allowed(mode,['human','qa']);
 for(const [id,r] of Object.entries(records)){
  const c=data.cases.find(c=>c.case_id===id);
  if(!c||r.case_id!==id||!r.initial)throw new Error('Saved case does not match this pilot.');
  allowed(r.initial.target_clear,['yes','no','unsure']);allowed(r.initial.top1,['yes','partial','no','unsure']);
  if(r.choice)allowed(r.choice,[...c.choices.map(x=>x.id),'neither','unsure']);
 }
 return {schema_version:1,run_id:data.run_id,revision:data.revision,label_source:mode==='qa'?'qa_synthetic':'human_manual_review',
  purpose:'Descriptive policy replay from choices collected after the first-result judgment; not randomized treatment outcomes.',
  completed_count:Object.values(records).filter(r=>r.choice).length,total_cases:data.cases.length,records:Object.values(records)};
}
