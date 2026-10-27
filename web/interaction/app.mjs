import {storageKey,recordFirst,recordChoice,exportAnswers} from './state.mjs';
const $=id=>document.getElementById(id),mode=new URLSearchParams(location.search).get('mode')==='qa'?'qa':'human';
let data,records={},index=0,dirty=false,active=null,end=null,start=null;
const time=n=>`${Math.floor(n/60)}:${String(Math.floor(n%60)).padStart(2,'0')}`;
const fail=e=>{$('error').textContent=e.message;$('error').hidden=false;};
function save(next){localStorage.setItem(storageKey(data,mode),JSON.stringify(next));records=next;dirty=false;}
function play(c,full=false,autoplay=true){
 active=c;end=full?c.end:c.preview_end;
 start=full?c.start:c.preview_start;$('player').currentTime=start;
 $('playing').textContent=`${c.id} · ${full?'Full segment':'Quick preview'} · ${time(full?c.start:c.preview_start)}–${time(end)}`;
 for(const el of $('choices').children)el.classList.toggle('selected',el.dataset.id===c.id);
 if(autoplay)$('player').play().catch(()=>{$('playing').textContent+=' · press Play';});
}
function show(i){
 index=i;dirty=false;active=null;end=null;$('player').pause();$('error').hidden=true;
 const c=data.cases[i],saved=records[c.case_id];
 $('case-number').textContent=`SEARCH ${i+1} / ${data.cases.length}`;$('query').textContent=c.query;
 $('first').reset();$('second').reset();$('first').hidden=Boolean(saved?.initial);$('second').hidden=!saved?.initial;
 $('phase').textContent=saved?.initial?'Compare the retrieved choices. No answer is preselected.':'Only the first result is shown. Save your judgment to reveal the alternatives.';
 $('choices').replaceChildren();
 for(const candidate of saved?.initial?c.choices:c.choices.slice(0,1)){
  const b=document.createElement('button');b.type='button';b.className='candidate';b.dataset.id=candidate.id;b.setAttribute('aria-label',`Preview choice ${candidate.id}`);
  const img=document.createElement('img');img.src=candidate.thumbnail_url;img.alt=`Midpoint of choice ${candidate.id}`;
  const info=document.createElement('div');info.className='candidate-info';info.textContent=`${candidate.id} · ${time(candidate.start)}–${time(candidate.end)}`;
  b.append(img,info);b.addEventListener('click',()=>play(candidate));$('choices').append(b);
 }
 $('player').poster=c.choices[0].thumbnail_url;$('player').onloadedmetadata=()=>play(c.choices[0],false,false);$('player').src=c.media_url;
 $('answer').replaceChildren();
 for(const [value,label] of [['','Choose…'],...c.choices.map(x=>[x.id,`Choice ${x.id}`]),['neither','None of these'],['unsure','Not sure']]){
  const o=document.createElement('option');o.value=value;o.textContent=label;$('answer').append(o);
 }
 $('answer').value=saved?.choice||'';
 $('first-summary').textContent=saved?.initial?`Saved first judgment: target ${saved.initial.target_clear}; first result ${saved.initial.top1}. Locked after alternatives were revealed.`:'';
 $('question').textContent=saved?.initial?c.question:'';
 $('queue').replaceChildren();
 for(const [j,row] of data.cases.entries()){
  const b=document.createElement('button');b.type='button';b.className=`queue-item ${j===i?'active':''}`;b.setAttribute('aria-current',j===i?'true':'false');
  const num=document.createElement('span');num.className='queue-index';num.textContent=records[row.case_id]?.choice?'✓':String(j+1);
  const title=document.createElement('span');title.className='queue-title';title.textContent=row.query;b.append(num,title);
  b.addEventListener('click',()=>{if(dirty&&!confirm('Leave without saving these changes?'))return;show(j);});$('queue').append(b);
 }
 const complete=Object.values(records).filter(r=>r.choice).length;
 $('progress').textContent=`${complete} / ${data.cases.length} saved`;$('done').hidden=complete!==data.cases.length;$('export').disabled=!Object.keys(records).length;
}
$('player').addEventListener('play',()=>{if(start!==null&&end!==null&&($('player').currentTime>=end||$('player').currentTime<start))$('player').currentTime=start;});
$('player').addEventListener('timeupdate',()=>{if(end!==null&&$('player').currentTime>=end)$('player').pause();});
$('full-interval').addEventListener('click',()=>{if(active)play(active,true);});
for(const form of [$('first'),$('second')])form.addEventListener('input',()=>{dirty=true;});
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue='';}});
$('first').addEventListener('submit',e=>{
 e.preventDefault();try{const c=data.cases[index];save({...records,[c.case_id]:recordFirst(c.case_id,{target_clear:$('target-clear').value,top1:$('top1').value},new Date().toISOString(),records[c.case_id])});show(index);$('choices').scrollIntoView({block:'start'});}catch(e){fail(e);}
});
$('second').addEventListener('submit',e=>{
 e.preventDefault();try{const c=data.cases[index];save({...records,[c.case_id]:recordChoice(records[c.case_id],$('answer').value,new Date().toISOString(),c)});
 let next=data.cases.findIndex((x,i)=>i>index&&!records[x.case_id]?.choice);if(next<0)next=data.cases.findIndex(x=>!records[x.case_id]?.choice);
 show(next<0?index:next);(next<0?$('done'):$('content')).scrollIntoView({block:'start'});}catch(e){fail(e);}
});
$('export').addEventListener('click',()=>{
 try{const payload=exportAnswers(data,records,mode);const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download=`${data.run_id}-${mode}-answers.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 $('export-status').textContent=`Export requested: ${payload.completed_count} completed searches. Check your downloads.`;}catch(e){fail(e);}
});
fetch('data.json').then(r=>{if(!r.ok)throw new Error('Could not load this pilot.');return r.json();}).then(value=>{
 data=value;records=JSON.parse(localStorage.getItem(storageKey(data,mode))||'{}');exportAnswers(data,records,mode);
 $('qa').hidden=mode!=='qa';$('failures').hidden=!data.failed_count;$('failures').textContent=`${data.failed_count} of ${data.planned_count} selected videos could not be prepared. They remain recorded as failures.`;
 $('content').hidden=false;const first=data.cases.findIndex(c=>!records[c.case_id]?.choice);show(first<0?0:first);
}).catch(fail);
