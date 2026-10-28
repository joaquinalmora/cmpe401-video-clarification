const byId = id => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };
const time = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
const range = item => `${time(item.start)}–${time(item.end)}`;
const exactRange = (start, end) => `${start.toFixed(2)}–${end.toFixed(2)} s`;
const MODES = {
  real_models_generated_video: ['Real models · generated video', 'Real models, generated video',
    'CLIP and Moment-DETR ran on a generated test clip. The search behaviour and timings are real; the clip has no natural events to find.'],
  synthetic_fixture: ['Synthetic test fixture', 'Synthetic test fixture',
    'Stand-in model backends produced these candidates to test the pipeline. Nothing here reflects model behaviour.'],
};

function span(track, start, end, className, label) {
  const bar = document.createElement('span');
  bar.className = className;
  bar.style.left = `${100 * start / 300}%`;
  bar.style.width = `${100 * (end - start) / 300}%`;
  bar.title = `${label}: ${exactRange(start, end)}`;
  track.append(bar);
}

function cell(row, label, value, detail) {
  const td = document.createElement('td');
  td.dataset.label = label;
  td.textContent = value;
  if (detail) {
    const small = document.createElement('span');
    small.className = 'cell-detail';
    small.textContent = detail;
    td.append(small);
  }
  row.append(td);
}

function render(data) {
  const [mode, evidenceLabel, evidenceText] = MODES[data.evidenceMode];
  text('mode-label', mode);
  text('evidence-label', evidenceLabel);
  text('evidence-description', evidenceText);
  text('query', data.query);
  text('query-caption', `“${data.query}”`);
  text('source-format', `${data.prefix.width}×${data.prefix.height} · ${data.prefix.frames} frames · first 300 s`);
  span(byId('relevance-track'), 0, 300, 'interval scanned', 'Coarse scan, one frame every 2 s');

  const video = byId('video');
  let stopAt = null;
  async function play(candidate, label) {
    stopAt = candidate.end;
    video.currentTime = candidate.start;
    text('playback-status', `${label}: ${exactRange(candidate.start, candidate.end)}`);
    try { await video.play(); }
    catch (error) { text('playback-status', `Playback did not start (${error.name}). Use the video controls to retry.`); }
  }
  video.addEventListener('timeupdate', () => {
    if (stopAt !== null && video.currentTime >= stopAt) { video.pause(); stopAt = null; }
  });
  video.addEventListener('error', () => text('playback-status', 'The embedded video could not be decoded. The run record remains available.'));

  const tracks = byId('policy-tracks');
  const rows = byId('policy-rows');
  const lists = byId('policy-candidates');
  for (const policy of data.policies) {
    const line = document.createElement('div');
    line.className = 'timeline-row';
    line.dataset.policy = policy.id;
    const name = document.createElement('span');
    name.textContent = policy.label.split(',')[0];
    const track = document.createElement('div');
    track.className = 'track policy-track';
    for (const window of policy.windows || []) {
      const [start, end] = data.windowsGeometry[window];
      span(track, start, end, 'interval searched', `${policy.label}, window ${window}`);
    }
    for (const candidate of policy.candidates) span(track, candidate.start, candidate.end, 'interval candidate', 'Candidate');
    line.append(name, track);
    tracks.append(line);

    const row = document.createElement('tr');
    row.dataset.policy = policy.id;
    cell(row, 'Policy', policy.label, policy.description);
    cell(row, 'Windows searched', policy.windows ? policy.windows.map(w => `W${w}`).join(', ') : 'none',
      policy.status === 'complete' ? null : `${policy.status}${policy.reason ? `: ${policy.reason}` : ''}`);
    cell(row, 'Video searched', `${policy.cost.window_seconds} s`, policy.cost.coarse_frames ? `plus a ${policy.cost.coarse_frames}-frame coarse scan` : null);
    cell(row, 'Candidates', String(policy.candidates.length));
    cell(row, 'Model calls', String(policy.cost.fine_calls), policy.cost.coarse_frames ? 'plus CLIP coarse scan' : null);
    cell(row, 'Cost', `${policy.cost.seconds.toFixed(1)} s`, policy.cost.failed_seconds ? `${policy.cost.failed_seconds.toFixed(1)} s failed work` : null);
    rows.append(row);

    const details = document.createElement('details');
    details.dataset.policy = policy.id;
    const summary = document.createElement('summary');
    summary.textContent = `${policy.label}: ${policy.candidates.length} candidates`;
    const list = document.createElement('ol');
    list.className = 'candidate-list';
    for (const candidate of policy.candidates) {
      const item = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'button';
      const origin = candidate.origins[0];
      button.textContent = `${range(candidate)} · window ${origin.window_id}, rank ${origin.candidate_rank + 1}, score ${origin.score.toFixed(2)}`;
      button.addEventListener('click', () => play(candidate, policy.label));
      item.append(button);
      list.append(item);
    }
    details.append(summary, list);
    lists.append(details);
  }
  if (data.relevance) {
    const ranked = data.relevance.map((value, window) => ({value, window})).sort((a, b) => b.value - a.value || a.window - b.window);
    const note = document.createElement('p');
    note.className = 'section-note';
    note.textContent = `Coarse relevance (mean CLIP cosine, not a probability): ${ranked.map(r => `W${r.window} ${r.value.toFixed(4)}`).join(' > ')}.`;
    lists.before(note);
  }
  for (const stage of data.stages) {
    const row = document.createElement('tr');
    cell(row, 'Stage', stage.stage);
    cell(row, 'Status', stage.status);
    cell(row, 'Wall time', `${stage.wallSeconds.toFixed(1)} s`);
    cell(row, 'Peak memory', `${Math.round(stage.peakRssBytes / 1e6)} MB`);
    byId('stage-rows').append(row);
  }
  video.src = `data:video/mp4;base64,${data.videoBase64}`;
  for (const id of ['workbench', 'policy-section', 'stage-section']) byId(id).hidden = false;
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
