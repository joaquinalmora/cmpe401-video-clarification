const byId = id => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };
const time = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
const range = candidate => `${time(candidate.start)}–${time(candidate.end)}`;
const exactRange = (start, end) => `${start.toFixed(2)}–${end.toFixed(2)} s`;
const bytesFromBase64 = value => Uint8Array.from(atob(value), char => char.charCodeAt(0));

function interval(track, start, end, duration, description) {
  const bar = document.createElement('span');
  bar.className = 'interval';
  bar.dataset.start = start;
  bar.dataset.end = end;
  bar.style.left = `${100 * start / duration}%`;
  bar.style.width = `${100 * (end - start) / duration}%`;
  bar.title = `${description}: ${exactRange(start, end)}`;
  bar.setAttribute('aria-label', bar.title);
  track.append(bar);
}

function row(parent, cells) {
  const tr = document.createElement('tr');
  for (const [label, value] of cells) {
    const td = document.createElement('td');
    td.dataset.label = label;
    td.textContent = value;
    tr.append(td);
  }
  parent.append(tr);
  return tr;
}

function measurement(parent, label, value) {
  const div = document.createElement('div');
  const dt = document.createElement('dt');
  const dd = document.createElement('dd');
  dt.textContent = label;
  dd.textContent = value;
  div.append(dt, dd);
  parent.append(div);
}

function render(data) {
  if (data.schemaVersion !== 1 || !['real_models_generated_video', 'synthetic_fixture'].includes(data.evidenceMode)) {
    throw new Error('This replay format or evidence mode is not supported. Export a new viewer from the recorded run.');
  }
  const real = data.evidenceMode === 'real_models_generated_video';
  text('inference-label', real ? 'Real pretrained inference' : 'Fixture predictions');
  text('inference-description', real ? 'This replay uses a generated source and a scripted reply. No new inference runs here.' : 'This replay uses synthetic fixture predictions and a scripted reply. No model inference is represented.');
  text('source-title', data.sourceTitle);
  text('source-duration', `${time(data.duration)} source`);
  text('query', data.query);
  text('reply', data.reply);
  text('shown-range', data.shown ? range(data.shown) : 'No result');
  text('selected-range', data.selected ? range(data.selected) : 'Unresolved');
  const completed = data.windows.filter(window => window.status === 'complete').length;
  text('scan-description', `${data.metrics.coarseFrames} frames sampled across the full source. ${data.windows.length} windows ranked by mean similarity.`);
  text('localize-description', `${completed} detailed windows completed. ${data.candidates.length} global candidates recorded.`);
  text('reply-description', data.selected ? `The recorded “${data.reply}” reply selected another saved candidate. This is not a measured improvement.` : 'The recorded reply did not resolve a candidate. No result is inferred for the unsearched regions.');
  text('timeline-mid', time(data.duration / 2));
  text('timeline-end', time(data.duration));
  for (const [start, end] of data.coverage.searched_union) interval(byId('coverage-track'), start, end, data.duration, 'Detailed localization completed');
  if (data.shown) interval(byId('shown-track'), data.shown.start, data.shown.end, data.duration, 'Shown');
  if (data.selected) interval(byId('selected-track'), data.selected.start, data.selected.end, data.duration, 'After scripted reply');
  const gaps = data.coverage.unsearched_regions.map(([start, end]) => `${time(start)}–${time(end)}`).join(', ');
  text('coverage-caption', `${data.coverage.completed_seconds} of ${data.duration} seconds covered by completed detailed windows.${gaps ? ` Not localized: ${gaps}.` : ' No unlocalized gap remains.'}`);

  for (const window of data.windows) {
    const status = window.status === 'complete' ? `Completed, priority ${window.priority + 1}` : window.status === 'not_requested' ? 'Not requested' : window.status.replaceAll('_', ' ');
    const tr = row(byId('window-rows'), [
      ['Window', `Window ${window.windowId}`], ['Interval', exactRange(...window.region)],
      ['Mean cosine', window.relevance.toFixed(9)], ['Request', status],
      ['Worker time', window.workerSeconds === null ? 'Not run' : `${window.workerSeconds.toFixed(3)} s`],
    ]);
    if (window.selected) tr.className = 'state-selected';
  }
  for (const [index, candidate] of data.candidates.entries()) {
    row(byId('candidate-rows'), [
      ['Candidate', String(index + 1)], ['Global interval', exactRange(candidate.start, candidate.end)],
      ['Origin / rank / score', candidate.origins.map(origin => `Window ${origin.window_id} / ${origin.candidate_rank} / ${origin.score.toFixed(6)}`).join('; ')],
    ]);
  }
  if (!data.candidates.length) text('candidates-summary', 'No candidates recorded');
  const m = data.metrics;
  for (const [label, value] of [
    ['Execution elapsed', `${m.executionSeconds.toFixed(2)} s`],
    ['Charged / budget', `${m.grossChargedSeconds.toFixed(2)} / ${m.grossCapSeconds} s`],
    ['Sampled peak RSS', `${(m.peakRssBytes / 1e9).toFixed(3)} GB`], ['CPU threads', String(m.cpuThreads)],
  ]) measurement(byId('cost-summary'), label, value);
  for (const [label, value] of [
    ['Coarse sampled frames', m.coarseFrames], ['Coarse image forward batches', m.coarseImageForwards],
    ['Coarse text forwards', m.coarseTextForwards], ['Localizer-head calls', m.localizerCalls],
    ['Window video encoding requests', m.videoEncodingRequests], ['Window text encoding requests', m.textEncodingRequests],
    ['Completed window seconds, summed', data.coverage.completed_window_seconds],
    ['Completed source seconds, union', data.coverage.completed_seconds],
  ]) measurement(byId('counter-list'), label, String(value));

  const traceUrl = URL.createObjectURL(new Blob([bytesFromBase64(data.traceBase64)], {type: 'application/json'}));
  byId('download-trace').href = traceUrl;
  byId('download-trace').hidden = false;
  window.addEventListener('pagehide', () => URL.revokeObjectURL(traceUrl), {once: true});
  const video = byId('video');
  let stopAt = null;
  let playbackSequence = 0;
  async function play(candidate, label) {
    const sequence = ++playbackSequence;
    stopAt = candidate.end;
    video.currentTime = candidate.start;
    text('playback-status', `${label}: ${exactRange(candidate.start, candidate.end)}`);
    try { await video.play(); }
    catch (error) {
      if (sequence === playbackSequence) text('playback-status', `Playback did not start (${error.name}). Use the video controls to retry.`);
    }
  }
  byId('play-shown').addEventListener('click', () => play(data.shown, 'Shown'));
  byId('play-selected').addEventListener('click', () => play(data.selected, 'After scripted reply'));
  video.addEventListener('timeupdate', () => {
    if (stopAt !== null && video.currentTime >= stopAt) {
      video.pause();
      stopAt = null;
    }
  });
  video.addEventListener('seeking', () => { if (stopAt !== null && video.currentTime > stopAt) stopAt = null; });
  video.addEventListener('loadedmetadata', () => {
    byId('play-shown').disabled = !data.shown;
    byId('play-selected').disabled = !data.selected;
  });
  video.addEventListener('error', () => {
    text('playback-status', 'The embedded video could not be decoded. Run evidence and replay download remain available.');
    byId('play-shown').disabled = true;
    byId('play-selected').disabled = true;
  });
  video.src = `data:video/mp4;base64,${data.videoBase64}`;
  for (const id of ['workbench', 'window-section', 'cost-section']) byId(id).hidden = false;
  byId('load-status').hidden = true;
  document.body.dataset.state = 'ready';
}

try {
  render(JSON.parse(byId('run-data').textContent));
} catch (error) {
  document.body.dataset.state = 'error';
  byId('load-status').hidden = true;
  byId('error-note').hidden = false;
  text('error-note', `Unable to open this run record. ${error.message}`);
}
