const matches = ['A','B','both','neither','unsure'];
function requireChoice(value, allowed) {
  if (!allowed.includes(value)) throw new Error('Please answer each question, or choose Not sure.');
  return value;
}
function requireMode(mode) { return requireChoice(mode, ['human','qa']); }
export function storageKey(data, mode) {
  return `cmpe401-clarification-v1:${data.set_id}:${data.revision}:${requireMode(mode)}`;
}
export function recordInitial(caseId, values, time, existing) {
  if (existing?.initial) throw new Error('The first impression is locked after the draft question is shown.');
  return {case_id:caseId, initial_saved_at:time, question_revealed_at:time,
    initial:{matches:requireChoice(values.matches,matches),
      action:requireChoice(values.action,['ask','answer','all','absent','unsure']),
      preview_clicked:[...new Set(values.preview_clicked || [])].filter(x=>['A','B'].includes(x))}};
}
export function recordQuestion(previous, values, time) {
  if (!previous?.initial || !previous.initial_saved_at) throw new Error('Save your first impression first.');
  return {...previous, completed_at:time,
    question_review:{target_matches:requireChoice(values.target_matches,matches),
      helpfulness:requireChoice(values.helpfulness,['yes','unnecessary','no','unsure']),
      question_grounded:requireChoice(values.question_grounded,['yes','no','unsure']),
      notes:String(values.notes || '').trim().slice(0,2000)}};
}
export function canOpenCase(data, records, caseId) {
  const selected = data.cases.find(c=>c.id===caseId);
  return Boolean(selected) && (selected.role==='practice' ||
    data.cases.filter(c=>c.role==='practice').every(c=>records[c.id]?.question_review));
}
export function exportReview(data, records, mode) {
  requireMode(mode);
  const cases = new Map(data.cases.map(c=>[c.id,c]));
  for (const [id,r] of Object.entries(records)) {
    if (!cases.has(id) || r.case_id !== id || !r.initial) throw new Error('Review contains an unknown or invalid case.');
  }
  const rows = Object.values(records).map(r=>({...r,source_video_id:cases.get(r.case_id).source_video_id,source_qid:cases.get(r.case_id).source_qid}));
  const practiceCases=data.cases.filter(c=>c.role==='practice');
  const practiceRows=rows.filter(r=>cases.get(r.case_id).role==='practice');
  const reviewRows=rows.filter(r=>cases.get(r.case_id).role!=='practice');
  const practice=practiceCases.length ? {practice_records:practiceRows,
    practice_completed_count:practiceRows.filter(r=>r.question_review).length,
    practice_total_cases:practiceCases.length, prior_exposure:'Retry after draft-v1; not independent blind evaluation.'} : {};
  return {schema_version:practiceCases.length?2:1,set_id:data.set_id,draft_revision:data.revision,
    label_source:mode==='qa'?'qa_synthetic':'human_manual_review',
    purpose:'Validation of drafted examples; not evidence of learned-policy or interaction-effectiveness gains.',
    completed_count:reviewRows.filter(r=>r.question_review).length,total_cases:data.cases.length-practiceCases.length,records:reviewRows,...practice};
}
