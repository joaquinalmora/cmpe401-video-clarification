let data, index = 0, labels = {}, previewEnd = null, referenceExposed = false;
const $ = id => document.getElementById(id);
const seconds = n => `${Math.floor(n / 60)}:${String(Math.floor(n % 60)).padStart(2, '0')}`;
const storageKey = () => `cmpe401-review-v1:${data.run_id}`;
function refreshQueue() {
  $('queue').replaceChildren();
  data.rows.forEach((row, i) => {
    const button = document.createElement('button');
    button.className = `queue-item ${i === index ? 'active' : ''} ${labels[row.qid] ? 'reviewed' : ''}`;
    button.type = 'button';
    button.setAttribute('aria-current', i === index ? 'true' : 'false');
    const n = document.createElement('span'); n.className = 'queue-index'; n.textContent = labels[row.qid] ? '✓' : String(i + 1).padStart(2, '0');
    const title = document.createElement('span'); title.className = 'queue-title'; title.textContent = row.query;
    button.append(n, title); button.addEventListener('click', () => show(i)); $('queue').append(button);
  });
  $('progress').textContent = `${Object.keys(labels).length} / ${data.rows.length} saved`;
  $('export').disabled = !Object.keys(labels).length;
}
function show(i) {
  index = i; previewEnd = null;
  const row = data.rows[index], previous = labels[row.qid];
  referenceExposed = Boolean(previous?.reference_exposed);
  $('reference').open = false;
  $('query').textContent = row.query;
  $('case-number').textContent = `Case ${String(index + 1).padStart(2, '0')} / ${data.rows.length}`;
  $('player').src = row.media_url;
  $('playing').textContent = `Full video · ${seconds(row.duration)}`;
  $('saved').textContent = previous ? 'Previously saved' : '';
  $('ambiguity').value = previous?.ambiguity || '';
  $('choice').value = previous?.selected_candidate || '';
  $('question').value = previous?.proposed_question || '';
  $('notes').value = previous?.notes || '';
  $('reference-text').textContent = row.references.map(w => `${seconds(w[0])}–${seconds(w[1])}`).join(', ');
  $('candidates').replaceChildren();
  row.candidates.forEach(c => {
    const button = document.createElement('button'); button.type = 'button'; button.className = 'candidate';
    button.setAttribute('aria-label', `Preview candidate ${c.rank}, ${seconds(c.start)} to ${seconds(c.end)}`);
    const image = document.createElement('img'); image.src = c.thumbnail_url; image.alt = `Midpoint of candidate ${c.rank}`;
    const info = document.createElement('div'); info.className = 'candidate-info';
    const top = document.createElement('div'); top.className = 'candidate-top';
    const rank = document.createElement('span'); rank.textContent = `Candidate ${c.rank}`;
    const interval = document.createElement('span'); interval.textContent = `${seconds(c.start)}–${seconds(c.end)}`;
    const score = document.createElement('div'); score.className = 'candidate-score'; score.textContent = `Model score ${c.score.toFixed(3)}`;
    top.append(rank, interval); info.append(top, score); button.append(image, info);
    button.addEventListener('click', () => {
      document.querySelectorAll('.candidate').forEach(el => el.classList.remove('selected')); button.classList.add('selected');
      previewEnd = c.end; $('player').currentTime = c.start;
      $('playing').textContent = `Previewing candidate ${c.rank} · ${seconds(c.start)}–${seconds(c.end)}`;
      $('player').play().catch(() => { $('playing').textContent += ' · press Play'; });
    });
    $('candidates').append(button);
  });
  refreshQueue();
}
$('player').addEventListener('timeupdate', () => {
  if (previewEnd !== null && $('player').currentTime >= previewEnd) { $('player').pause(); previewEnd = null; }
});
$('full-video').addEventListener('click', () => {
  previewEnd = null; $('player').currentTime = 0; $('player').play().catch(() => {}); $('playing').textContent = 'Full video';
});
$('reference').addEventListener('toggle', () => { if ($('reference').open) referenceExposed = true; });
$('review-form').addEventListener('submit', event => {
  event.preventDefault(); const row = data.rows[index];
  const label = {qid: row.qid, vid: row.vid, source_video_id: row.source_video_id, query: row.query,
    ambiguity: $('ambiguity').value, selected_candidate: $('choice').value,
    proposed_question: $('question').value.trim(), notes: $('notes').value.trim(),
    reference_exposed: referenceExposed, reviewed_at: new Date().toISOString()};
  const next = {...labels, [row.qid]: label};
  try { localStorage.setItem(storageKey(), JSON.stringify(next)); labels = next; }
  catch { $('saved').textContent = 'Browser storage unavailable. Review was not saved.'; return; }
  if (index + 1 < data.rows.length) show(index + 1);
  else { refreshQueue(); $('saved').textContent = 'Saved. Export your review labels when ready.'; }
});
$('export').addEventListener('click', () => {
  const payload = {schema_version: 1, run_id: data.run_id, label_source: 'human_manual_review',
    warning: 'These are human judgments, not trained-policy outputs or measured clarification gains.', labels: Object.values(labels)};
  const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], {type: 'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = `${data.run_id}-human-review.json`; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
fetch('data.json').then(r => { if (!r.ok) throw new Error(`Could not load review data (${r.status})`); return r.json(); }).then(value => {
  data = value; if (!data.rows.length) throw new Error('No completed clips are available to review.');
  try { labels = JSON.parse(localStorage.getItem(storageKey()) || '{}'); } catch { labels = {}; }
  if (!labels || typeof labels !== 'object' || Array.isArray(labels)) labels = {};
  const valid = new Set(data.rows.map(r => String(r.qid)));
  labels = Object.fromEntries(Object.entries(labels).filter(([key]) => valid.has(key)));
  $('content').hidden = false; show(0);
}).catch(error => { $('error').hidden = false; $('error').textContent = error.message; $('progress').textContent = 'Unavailable'; });
