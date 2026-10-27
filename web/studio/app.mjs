/* The exported presenter is used by the browser and by process-level checks. */
export function formatTime(seconds) {
  const whole=Math.floor(seconds);
  return `${Math.floor(whole/60)}:${String(whole%60).padStart(2,'0')}`;
}

export function describeSession(session) {
  if(!session)return {label:'Ready to search',description:'Search to find the first moment.',window:null,rangeLabel:'No result yet',showReplies:false,showFinish:false,canCancel:false,busy:false};
  const status=session.status;
  const busy=['searching','pending_recovery','searching_again'].includes(status);
  const awaiting=status==='awaiting_reply';
  const labels={searching:'Searching video',awaiting_reply:'Ready for clarification',pending_recovery:'Searching again',searching_again:'Searching again',complete:'Result ready',unresolved:'No compatible result',cancelled:'Cancelled',failed:'Search stopped'};
  const descriptions={searching:'Finding the first moment. You can cancel while it runs.',awaiting_reply:'Where is the moment you meant, relative to the shown result?',pending_recovery:'Searching the region indicated by your reply.',searching_again:'Searching the region indicated by your reply.',complete:'The selected moment is ready to check in the video.',unresolved:'No compatible moment was returned. Try a different query in a new search.',cancelled:'The session was cancelled. You can start a new search.',failed:session.error||'The search stopped before a result was ready. Try a new search.'};
  let description=descriptions[status];
  if(status==='complete'&&session.reply==='unsure')description='The initial moment was kept unchanged because you were not sure.';
  if(status==='complete'&&session.reply===null)description='The initial moment was kept without a clarification.';
  if(session.reason==='budget_exhausted')description=session.selected?'Kept an existing compatible moment. The recovery budget is exhausted.':'The recovery budget is exhausted. Try a different query in a new search.';
  const window=awaiting||status==='pending_recovery'||status==='searching_again'?session.shown:status==='complete'?session.selected:null;
  return {label:labels[status],description,window,rangeLabel:window?`${formatTime(window.start)} to ${formatTime(window.end)}`:'No selected interval',showReplies:awaiting,showFinish:awaiting,canCancel:busy||awaiting,busy};
}

function mountStudio() {
  const byId=id=>document.getElementById(id);
  const ui=Object.fromEntries(['query','strategy','search-form','search-button','search-label','cancel-button','reply-options','finish-button','mode-tag','mode-note','video','video-name','video-length','current-query','result-heading','range-heading','selected-range','status-label','feedback-description','reply-count','play-moment','play-label','media-note','shown-bar','selected-bar','playhead','request-count','worker-count','elapsed-time','peak-memory','event-list','trace-link','budget-note','query-help','error-region','error-message','retry-config','retry-poll'].map(id=>[id,byId(id)]));
  let config=null,session=null,requesting=false,generation=0,pollTimer=null,stopAt=null;
  const terminal=new Set(['complete','unresolved','cancelled','failed']);
  const strategyHelp={recover_if_empty:'Search again if no existing moment matches your reply.',filter:'Choose among existing moments without another retrieval.',always_search:'Run one new search after a directional reply when a region is available.'};
  const eventNames={initial_prediction:'Initial retrieval recorded',reply:'Clarification recorded',recovery_prediction:'Recovery result recorded',recovery_failed:'Recovery stopped',cancel:'Session cancelled',finish:'Initial result kept'};

  function localUrl(path) {
    const url=new URL(path,window.location.href);
    if(url.origin!==window.location.origin)throw new Error('This studio only uses local session resources.');
    return url.href;
  }
  async function api(path,body) {
    const response=await fetch(localUrl(path),body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
    const payload=await response.json();
    if(!response.ok)throw new Error(payload.error||'The local studio could not complete this request.');
    return payload;
  }
  function error(message,{configuration=false,poll=false}={}) {
    ui['error-message'].textContent=message;
    ui['error-region'].hidden=!message;
    ui['retry-config'].hidden=!configuration;
    ui['retry-poll'].hidden=!poll;
  }
  function bar(element,interval,duration) {
    element.setAttribute('x',interval?String(interval.start/duration*1000):'0');
    element.setAttribute('width',interval?String((interval.end-interval.start)/duration*1000):'0');
  }
  function render() {
    const view=describeSession(session);
    const active=session&&!terminal.has(session.status);
    ui['status-label'].textContent=view.label;
    ui['status-label'].dataset.busy=String(view.busy);
    ui['feedback-description'].textContent=view.description;
    ui['selected-range'].textContent=view.rangeLabel;
    ui['result-heading'].textContent=!session?'Video preview':session.status==='complete'?'Selected moment':'Shown moment';
    ui['range-heading'].textContent=session?.status==='awaiting_reply'?'Shown interval':'Selected interval';
    ui['search-button'].disabled=!config||requesting||Boolean(active);
    ui['search-button'].setAttribute('aria-busy',String(requesting||view.busy));
    ui['search-label'].textContent=view.busy?'Searching…':'Search video';
    ui.query.disabled=!config||requesting||Boolean(active);
    ui.strategy.disabled=!config||requesting||Boolean(active);
    ui['cancel-button'].hidden=!view.canCancel;
    ui['cancel-button'].disabled=requesting;
    ui['reply-options'].disabled=!view.showReplies||requesting;
    ui['finish-button'].hidden=!view.showFinish;
    ui['finish-button'].disabled=requesting;
    ui['reply-count'].textContent=session?.reply?'Reply recorded':'One reply';
    ui['play-moment'].disabled=!view.window;
    if(!view.window){ui.video.pause();stopAt=null;ui['play-label'].textContent='Play moment';}
    const duration=session?session.duration:config?config.video.duration:0;
    bar(ui['shown-bar'],session?session.shown:null,duration);
    bar(ui['selected-bar'],session?.status==='complete'?session.selected:null,duration);
    ui['current-query'].textContent=session?session.query:'';
    ui['trace-link'].hidden=!session;
    if(session) {
      ui['trace-link'].href=localUrl(`/api/session/${encodeURIComponent(session.id)}/trace`);
      ui['request-count'].textContent=String(session.retrieval_calls);
      ui['worker-count'].textContent=String(session.metrics.completed_workers);
      ui['elapsed-time'].textContent=`${session.metrics.wall_seconds.toFixed(2)} s`;
      ui['peak-memory'].textContent=session.metrics.peak_rss_bytes?`${(session.metrics.peak_rss_bytes/1000000).toFixed(1)} MB`:'Not sampled yet';
      const events=session.events.map(event=>{const li=document.createElement('li');li.textContent=eventNames[event.type]||event.type.replaceAll('_',' ');return li;});
      ui['event-list'].replaceChildren(...events);
    }
  }
  function schedulePoll(ticket) {
    if(session&&!terminal.has(session.status)&&session.status!=='awaiting_reply')pollTimer=setTimeout(()=>poll(ticket),350);
  }
  async function poll(ticket) {
    try {
      const result=await api(`/api/session/${encodeURIComponent(session.id)}`);
      if(ticket!==generation)return;
      session=result;render();schedulePoll(ticket);
    }catch(cause){if(ticket===generation)error(cause.message,{poll:true});}
  }
  async function mutate(path,payload) {
    const ticket=++generation;clearTimeout(pollTimer);requesting=true;error('');render();
    try {
      const result=await api(path,payload);
      if(ticket!==generation)return;
      session=result;stopAt=null;ui.video.pause();
    }catch(cause){if(ticket===generation)error(cause.message);}
    finally{if(ticket===generation){requesting=false;render();schedulePoll(ticket);}}
  }
  async function connect() {
    requesting=true;error('');render();
    try {
      config=await api('/api/config');
      ui.query.value=config.default_query;
      ui['video-name'].textContent=config.video.name;
      ui['video-length'].textContent=`${formatTime(config.video.duration)} total`;
      ui.video.src=localUrl(config.video.media_url);
      ui['mode-tag'].textContent=config.mode==='synthetic'?'Synthetic demo':'Local model';
      ui['mode-note'].textContent=config.mode==='synthetic'?'Generated video and fixture predictions. No model calls.':'Predictions from the configured local video model.';
      ui['budget-note'].textContent=`At most ${config.limits.max_recovery_calls} recovery search. Each retrieval has a ${config.limits.call_seconds} s time limit.`;
      ui.strategy.replaceChildren(...config.strategies.map(strategy=>{const option=document.createElement('option');option.value=strategy.id;option.textContent=strategy.label;return option;}));
      ui.strategy.value='recover_if_empty';
      byId('strategy-help').textContent=strategyHelp[ui.strategy.value];
    }catch(cause){config=null;ui['mode-tag'].textContent='Connection unavailable';error(cause.message,{configuration:true});}
    finally{requesting=false;render();}
  }

  ui['search-form'].addEventListener('submit',event=>{
    event.preventDefault();
    if(!ui.query.value.trim()){ui.query.setAttribute('aria-invalid','true');ui['query-help'].textContent='Describe a moment before searching.';ui.query.focus();return;}
    ui.query.removeAttribute('aria-invalid');ui['query-help'].textContent='Use a short description of what happens.';
    mutate('/api/search',{query:ui.query.value.trim(),strategy:ui.strategy.value});
  });
  ui.query.addEventListener('input',()=>{if(ui.query.value.trim())ui.query.removeAttribute('aria-invalid');});
  ui.strategy.addEventListener('change',()=>{byId('strategy-help').textContent=strategyHelp[ui.strategy.value];});
  for(const button of document.querySelectorAll('[data-reply]'))button.addEventListener('click',()=>mutate(`/api/session/${encodeURIComponent(session.id)}/reply`,{reply:button.dataset.reply}));
  ui['cancel-button'].addEventListener('click',()=>mutate(`/api/session/${encodeURIComponent(session.id)}/cancel`,{}));
  ui['finish-button'].addEventListener('click',()=>mutate(`/api/session/${encodeURIComponent(session.id)}/finish`,{}));
  ui['retry-config'].addEventListener('click',connect);
  ui['retry-poll'].addEventListener('click',()=>{error('');clearTimeout(pollTimer);poll(++generation);});
  ui['play-moment'].addEventListener('click',async()=>{
    const interval=describeSession(session).window;
    if(!ui.video.paused){ui.video.pause();stopAt=null;return;}
    ui.video.currentTime=interval.start;stopAt=interval.end;
    try{await ui.video.play();ui['media-note'].textContent='';}
    catch{ui['media-note'].textContent='Playback could not start. Try the video controls.';stopAt=null;}
  });
  ui.video.addEventListener('play',()=>{ui['play-label'].textContent='Pause moment';});
  ui.video.addEventListener('pause',()=>{ui['play-label'].textContent='Play moment';});
  ui.video.addEventListener('error',()=>{ui['media-note'].textContent='The configured video could not load. Check the local video file.';});
  ui.video.addEventListener('timeupdate',()=>{
    if(stopAt!==null&&ui.video.currentTime>=stopAt){ui.video.pause();stopAt=null;}
    if(config){const position=String(ui.video.currentTime/config.video.duration*1000);ui.playhead.setAttribute('x1',position);ui.playhead.setAttribute('x2',position);}
  });
  window.addEventListener('pagehide',()=>{generation++;clearTimeout(pollTimer);});
  connect();
}

if(typeof document!=='undefined')mountStudio();
