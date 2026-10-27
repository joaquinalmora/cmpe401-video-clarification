import {storageKey,startRecord,tickRecord,finishRecord,exportAnswers,validateRecords} from './state.mjs';
const $=id=>document.getElementById(id), esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let data,mode,key,records={},drafts={},index=0,running=false,lastTick=0,accepted=false;
const now=()=>new Date().toISOString();
function current(){return data.cases[index];}
function error(e){$('error').hidden=false;$('error').textContent=e.message||String(e);}
function persist(){localStorage.setItem(key,JSON.stringify({records,drafts,accepted}));}
function flush(){
 if(running&&lastTick){const t=performance.now(),id=current().case_id;records[id]=tickRecord(records[id],t-lastTick);lastTick=t;persist();}
}
function stopVideos(){document.querySelectorAll('video').forEach(v=>v.pause());}
function pause(){flush();running=false;lastTick=0;stopVideos();render();}
function start(){
 const c=current();records[c.case_id]=startRecord(c,now(),records[c.case_id]);running=true;lastTick=performance.now();persist();render();
}
function label(){const c=current(),part=data.cases.filter(x=>x.role===c.role);return `${c.role==='practice'?'Practice':'Review'} ${part.findIndex(x=>x.case_id===c.case_id)+1} of ${part.length}`;}
function render(){
 $('error').hidden=true;
 const completed=Object.values(records).filter(r=>r.status==='completed').length;
 if(!accepted){
  $('content').innerHTML=`<section class="intro"><div class="eyebrow">A short search exercise</div><h1>Find the moment that fits.</h1><p>You’ll read a request and review moments from a video. Sometimes you’ll get one result; sometimes you’ll be offered a choice.</p><ol><li>Look for <strong>one moment</strong> that matches the request. If several fit, choosing one is enough.</li><li>Use the early, middle and late previews, or play the full segment.</li><li>Choose a moment, <strong>None matches</strong>, or <strong>Not sure</strong>. Please don’t guess to make the system look correct.</li><li>Say whether the request was clear, then save. Saved responses are locked.</li></ol><p>There are ${data.cases.filter(c=>c.role==='practice').length} practice cases followed by ${data.cases.filter(c=>c.role==='study').length} review cases. Take breaks whenever you need. Visible, unpaused page time is recorded; no audio or camera recording is used.</p><p class="muted">Keep using this browser to resume. Export your answers before clearing browser data. ${data.unavailable_cases?`${data.unavailable_cases} preselected cases were unavailable and are not replaced.`:''}</p><button id="begin" class="primary">Start practice</button></section>`;
  $('begin').onclick=()=>{accepted=true;persist();render();};return;
 }
 if(index>=data.cases.length){
  $('content').innerHTML=`<section class="intro"><div class="eyebrow">Review complete</div><h1>Your answers are saved.</h1><p>Export the answer file to keep a copy and share it for analysis. Thank you for recording uncertainty as well as matches.</p><button id="final-export" class="primary">Export answers</button><p class="muted">${completed} of ${data.cases.length} cases completed. ${mode==='qa'?'These are synthetic QA responses, not human research answers.':''}</p></section>`;
  $('final-export').onclick=download;return;
 }
 const c=current(),r=records[c.case_id];
 const top=`<div class="toolbar"><span class="eyebrow">${label()}</span><progress value="${completed}" max="${data.cases.length}" aria-label="Completed cases"></progress></div>`;
 if(r?.status==='completed'){
  $('content').innerHTML=top+`<section class="saved"><h1>Response saved.</h1><p>Your response is locked. ${c.role==='practice'?'In the review, the same controls apply. “None matches” and “Not sure” are useful answers whenever they fit.':''}</p><button id="next" class="primary">${index===data.cases.length-1?'Finish review':c.role==='practice'&&data.cases[index+1]?.role==='study'?'Begin review':'Continue'}</button></section>`;
  $('next').onclick=()=>{index++;render();};return;
 }
 if(!running){
  $('content').innerHTML=top+`<section class="paused"><h1>${r?'Ready to resume?':c.role==='practice'?'Try the controls.':'Ready for the next request?'}</h1><p>${r?'Your partial response and recorded time are saved.':'The request and video moments appear when you start. You can pause at any time.'}</p><button id="start" class="primary">${r?'Resume case':'Start case'}</button></section>`;
  $('start').onclick=()=>safe(start);return;
 }
 const draft=drafts[c.case_id]||{};
 const card=choice=>`<article class="card"><h2>Moment ${esc(choice.id)}<span class="duration">${Math.round(choice.end-choice.start)} seconds</span></h2><video id="video-${choice.id}" controls preload="metadata" playsinline aria-label="Moment ${choice.id} video" src="${c.media_url}" poster="${choice.thumbnails[0]}"></video><div class="thumbs">${choice.previews.map((w,i)=>`<button type="button" class="preview" data-choice="${choice.id}" data-preview="${i}" aria-label="Play ${choice.previews.length===1?'short':i===0?'early':i===choice.previews.length-1?'late':'middle'} preview of moment ${choice.id}"><img src="${choice.thumbnails[i]}" alt="${choice.previews.length===1?'Short':i===0?'Early':i===choice.previews.length-1?'Late':'Middle'} preview frame"><span>${choice.previews.length===1?'Short preview':i===0?'Early':i===choice.previews.length-1?'Late':'Middle'}</span></button>`).join('')}</div><button type="button" class="full" data-choice="${choice.id}">Play full moment ${choice.id}</button><label class="radio choice"><input type="radio" name="choice" value="${choice.id}" ${draft.choice===choice.id?'checked':''}>Use moment ${choice.id}</label></article>`;
 $('content').innerHTML=top+`<div class="toolbar"><span class="tag">${c.action==='ask'?'Choose a moment':'One result offered'}</span><button id="pause" class="quiet">Pause</button></div><div class="eyebrow">Find one matching moment</div><h1>${esc(c.query)}</h1><p>${c.action==='ask'?'Which offered moment best fits this request? If several fit, choose one.':'Does this offered moment fit the request? You can reject it or record uncertainty.'}</p><form id="answer"><div class="cards">${c.choices.map(card).join('')}</div><div class="options"><label class="radio"><input type="radio" name="choice" value="neither" ${draft.choice==='neither'?'checked':''}>None matches</label><label class="radio"><input type="radio" name="choice" value="unsure" ${draft.choice==='unsure'?'checked':''}>Not sure</label></div><fieldset><legend>Was the request clear?</legend><div class="options">${[['clear','Clear'],['unclear','Unclear'],['unsure','Not sure']].map(([v,text])=>`<label class="radio"><input type="radio" name="clarity" value="${v}" ${draft.clarity===v?'checked':''}>${text}</label>`).join('')}</div></fieldset><div class="actions"><button class="primary" type="submit">Save response</button><p>Saving locks this response. You can pause or export partial answers instead.</p></div></form>`;
 $('pause').onclick=()=>safe(pause);
 $('answer').onchange=()=>{const f=new FormData($('answer'));drafts[c.case_id]={choice:f.get('choice'),clarity:f.get('clarity')};safe(persist);};
 $('answer').onsubmit=e=>{e.preventDefault();safe(()=>{flush();const f=new FormData($('answer'));records[c.case_id]=finishRecord(records[c.case_id],f.get('choice'),f.get('clarity'),now(),c);running=false;lastTick=0;stopVideos();delete drafts[c.case_id];persist();render();});};
 function play(choice,window){
  stopVideos();const v=$('video-'+choice.id);v.dataset.limit=window[1];
  const go=()=>{v.currentTime=window[0];v.play().catch(error);};
  if(v.readyState>=1)go();else v.addEventListener('loadedmetadata',go,{once:true});
 }
 for(const choice of c.choices){
  const v=$('video-'+choice.id);v.dataset.limit=choice.end;
  v.addEventListener('loadedmetadata',()=>{v.currentTime=choice.start;},{once:true});
  v.addEventListener('timeupdate',()=>{if(v.currentTime>=Number(v.dataset.limit)){v.pause();}});
  v.addEventListener('seeking',()=>{if(v.currentTime<choice.start-.1)v.currentTime=choice.start;if(v.currentTime>choice.end+.1)v.currentTime=choice.end;});
  v.addEventListener('error',()=>error(new Error('This video could not load. Pause and export your progress; do not guess from a missing video.')));
 }
 document.querySelectorAll('.preview').forEach(b=>b.onclick=()=>{const choice=c.choices.find(x=>x.id===b.dataset.choice);play(choice,choice.previews[Number(b.dataset.preview)]);});
 document.querySelectorAll('.full').forEach(b=>b.onclick=()=>{const choice=c.choices.find(x=>x.id===b.dataset.choice);play(choice,[choice.start,choice.end]);});
}
function safe(fn){try{fn();}catch(e){error(e);}}
function download(){safe(()=>{flush();const value=exportAnswers(data,records,mode),url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=`${data.run_id}-${mode}-answers.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);});}
$('export').onclick=download;
document.addEventListener('visibilitychange',()=>{if(document.hidden&&running)safe(pause);});
window.addEventListener('pagehide',()=>{if(running)safe(flush);});
setInterval(()=>{if(running)safe(flush);},1000);
try{
 const response=await fetch('data.json');if(!response.ok)throw new Error('Review data could not load.');data=await response.json();
 mode=new URLSearchParams(location.search).get('mode')==='qa'?'qa':'human';
 if(data.qa_fixture&&mode!=='qa')throw new Error('Synthetic fixture is available only in QA mode.');
 key=storageKey(data,mode);const saved=JSON.parse(localStorage.getItem(key)||'null');
 if(saved){records=validateRecords(data,saved.records);drafts=saved.drafts||{};accepted=!!saved.accepted;}
 index=data.cases.findIndex(c=>records[c.case_id]?.status!=='completed');if(index<0)index=data.cases.length;
 if(mode==='qa'){$('mode').hidden=false;$('mode').textContent='QA mode · Synthetic answers only · Human responses stay separate';}
 render();
}catch(e){error(e);$('content').innerHTML='<h1>The review could not start.</h1><p>Your existing browser data has not been overwritten. Keep it until the problem is resolved.</p>';$('export').disabled=true;}
