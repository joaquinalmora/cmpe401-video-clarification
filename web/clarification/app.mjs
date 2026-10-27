import {storageKey,recordInitial,recordQuestion,exportReview,canOpenCase} from './state.mjs';
const $=id=>document.getElementById(id);
const mode=new URLSearchParams(location.search).get('mode')==='qa'?'qa':'human';
let data, records={}, index=0, dirty=false, activeChoice=null, previewEnd=null, previewClicked=new Set();
const seconds=n=>`${Math.floor(n/60)}:${String(Math.floor(n%60)).padStart(2,'0')}`;
const matchText={A:'Only A',B:'Only B',both:'Both A and B',neither:'Neither',unsure:'Not sure'};
const actionText={ask:'Ask which moment they mean',answer:'Return a moment directly',all:'Return all matches',absent:'Neither shown moment fits',unsure:'Not sure'};
function save(next){
  try{localStorage.setItem(storageKey(data,mode),JSON.stringify(next));records=next;dirty=false;$('save-error').hidden=true;return true;}
  catch{$('save-error').textContent='Could not save in this browser. Your current answers are still on screen. Please keep this tab open.';$('save-error').hidden=false;return false;}
}
function refreshQueue(){
  $('queue').replaceChildren();
  const complete=Object.values(records).filter(r=>r.question_review).length;
  const payload=exportReview(data,records,mode);
  $('progress').textContent=`${payload.completed_count} / ${payload.total_cases} reviews saved`;
  $('set-description').textContent=payload.practice_total_cases
    ? `${payload.practice_completed_count} / ${payload.practice_total_cases} practice examples saved, then ${payload.total_cases} short reviews. Disagreement and “Not sure” are welcome.`
    : `${payload.total_cases} short examples. Disagreement and “Not sure” are welcome.`;
  $('finished').hidden=complete!==data.cases.length;
  $('export').disabled=!Object.keys(records).length;
  data.cases.forEach((c,i)=>{
    const button=document.createElement('button');button.type='button';
    button.className=`queue-item ${i===index?'active':''} ${records[c.id]?.question_review?'reviewed':records[c.id]?'partial':''}`;
    button.setAttribute('aria-current',i===index?'true':'false');
    button.disabled=!canOpenCase(data,records,c.id);
    const number=document.createElement('span');number.className='queue-index';number.textContent=records[c.id]?.question_review?'✓':records[c.id]?'½':String(i+1).padStart(2,'0');
    const title=document.createElement('span');title.className='queue-title';title.textContent=(c.role==='practice'?'Practice · ':'')+c.request;
    button.append(number,title);button.addEventListener('click',()=>{
      if(dirty&&!confirm('Your latest answers on this example are not saved. Leave this example?'))return;
      show(i);
    });$('queue').append(button);
  });
}
function playChoice(choice, autoplay=true){
  activeChoice=choice;previewEnd=choice.end;
  const player=$('player');player.currentTime=choice.start;
  $('playing').textContent=`Moment ${choice.id} · ${seconds(choice.start)}–${seconds(choice.end)}`;
  for(const button of $('choices').children)button.classList.toggle('selected',button.dataset.choice===choice.id);
  if(autoplay)player.play().catch(()=>{$('playing').textContent+=' · press Play';});
}
function show(i){
  index=i;dirty=false;previewClicked=new Set();activeChoice=null;previewEnd=null;
  const c=data.cases[index],saved=records[c.id];
  $('player').pause();$('player').poster=c.choices[0].thumbnail_url;
  $('player').onloadedmetadata=()=>playChoice(c.choices[0],false);
  $('player').src=c.media_url;
  $('request').textContent=c.request;
  $('case-number').textContent=c.role==='practice' ? `Practice ${i+1} · explained after saving` : `Review · ${c.id}`;
  $('field-guide').open=c.role==='practice';
  $('search-goal').hidden=!c.search_goal;
  $('search-goal').textContent=c.search_goal==='all' ? 'Search goal: return every matching moment.' : 'Search goal: find one particular moment the searcher has in mind.';
  $('practice-feedback').hidden=!(c.role==='practice' && saved?.question_review);
  $('practice-explanation').textContent=c.role==='practice' && saved?.question_review ? c.practice_explanation : '';
  $('save-final').textContent=c.role==='practice'?'Save & see explanation →':'Save & next example →';
  $('playing').textContent='Choose A or B to preview';
  $('choices').replaceChildren();
  for(const choice of c.choices){
    const button=document.createElement('button');button.type='button';button.className='candidate';button.dataset.choice=choice.id;button.setAttribute('aria-label',`Play moment ${choice.id}`);
    const image=document.createElement('img');image.src=choice.thumbnail_url;image.alt=`Midpoint of moment ${choice.id}`;
    const info=document.createElement('div');info.className='candidate-info';
    const top=document.createElement('div');top.className='candidate-top';
    const title=document.createElement('span');title.textContent=`▶ Moment ${choice.id}`;
    const duration=document.createElement('span');duration.textContent=`${(choice.end-choice.start).toFixed(1)} sec`;
    top.append(title,duration);info.append(top);button.append(image,info);
    button.addEventListener('click',()=>playChoice(choice));$('choices').append(button);
  }
  $('first-form').reset();$('question-form').reset();$('save-error').hidden=true;
  $('first-form').hidden=Boolean(saved?.initial);
  $('first-summary').hidden=!saved?.initial;
  $('question-form').hidden=!saved?.initial;
  // Clear these before deciding whether to reveal, including when revisiting another case.
  $('question').textContent='';$('intent').textContent='';$('answer-options').textContent='';
  if(saved?.initial){
    $('first-summary-text').textContent=`First impression: ${matchText[saved.initial.matches]} · ${actionText[saved.initial.action]}`;
    $('question').textContent=c.question;$('intent').textContent=c.intent;
    $('answer-options').textContent=c.choices.map(x=>`${x.id}: ${x.description}`).join(' · ');
    const review=saved.question_review;
    $('target').value=review?.target_matches||'';$('grounded').value=review?.question_grounded||'';
    $('helpfulness').value=review?.helpfulness||'';$('notes').value=review?.notes||'';
    $('saved').textContent=review?'Previously saved':'';
  }
  refreshQueue();
}
$('player').addEventListener('play',()=>{
  if(activeChoice){previewClicked.add(activeChoice.id);if($('player').currentTime>=activeChoice.end)$('player').currentTime=activeChoice.start;}
});
$('player').addEventListener('timeupdate',()=>{if(previewEnd!==null&&$('player').currentTime>=previewEnd)$('player').pause();});
$('full-video').addEventListener('click',()=>{
  activeChoice=null;previewEnd=null;$('player').currentTime=0;$('playing').textContent='Full video';$('player').play().catch(()=>{});
});
for(const form of [$('first-form'),$('question-form')])form.addEventListener('input',()=>{dirty=true;});
window.addEventListener('beforeunload',event=>{if(dirty){event.preventDefault();event.returnValue='';}});
$('first-form').addEventListener('submit',event=>{
  event.preventDefault();const c=data.cases[index];
  try{
    const record=recordInitial(c.id,{matches:$('matches').value,action:$('action').value,preview_clicked:[...previewClicked]},new Date().toISOString(),records[c.id]);
    if(save({...records,[c.id]:record})){show(index);$('question-form').scrollIntoView({block:'start'});}
  }catch(error){$('save-error').textContent=error.message;$('save-error').hidden=false;}
});
$('question-form').addEventListener('submit',event=>{
  event.preventDefault();const c=data.cases[index];
  try{
    const record=recordQuestion(records[c.id],{target_matches:$('target').value,question_grounded:$('grounded').value,helpfulness:$('helpfulness').value,notes:$('notes').value},new Date().toISOString());
    if(save({...records,[c.id]:record})){
      if(c.role==='practice') {show(index);$('practice-feedback').scrollIntoView({block:'start'});return;}
      let next=data.cases.findIndex((x,i)=>i>index&&!records[x.id]?.question_review);
      if(next<0)next=data.cases.findIndex(x=>!records[x.id]?.question_review);
      show(next<0?index:next);(next<0?$('finished'):$('content')).scrollIntoView({block:'start'});
    }
  }catch(error){$('save-error').textContent=error.message;$('save-error').hidden=false;}
});
$('practice-next').addEventListener('click',()=>{
  if(dirty&&!confirm('Your latest changes are not saved. Continue?'))return;
  const next=data.cases.findIndex(c=>!records[c.id]?.question_review);
  show(next<0?index:next);$('content').scrollIntoView({block:'start'});
});
$('export').addEventListener('click',()=>{
  const payload=exportReview(data,records,mode);
  const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download=`${data.set_id}-${mode}-answers.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  $('export-status').textContent=`Export requested: ${payload.completed_count} reviews and ${payload.practice_completed_count||0} practice examples. Check your downloads.`;
});
fetch('data.json').then(r=>{if(!r.ok)throw new Error('Could not load the examples.');return r.json();}).then(value=>{
  data=value;records=JSON.parse(localStorage.getItem(storageKey(data,mode))||'{}');
  exportReview(data,records,mode); // Reject mismatched storage rather than silently treating it as valid.
  $('qa-banner').hidden=mode!=='qa';$('content').hidden=false;
  const firstIncomplete=data.cases.findIndex(c=>!records[c.id]?.question_review);
  show(firstIncomplete<0?0:firstIncomplete);
}).catch(error=>{$('error').textContent=error.message;$('error').hidden=false;$('progress').textContent='Unavailable';});
