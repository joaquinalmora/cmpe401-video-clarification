/* Check the standalone report in a DOM and independently decode its embedded videos. */
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {JSDOM} = require(process.env.JSDOM_MODULE || 'jsdom');

const fixture = process.argv[2];
if (!fixture) {
  throw new Error('Usage: node verify_viewer.cjs PATH/TO/e2e/retry/report.html');
}
const dom = new JSDOM(fs.readFileSync(fixture, 'utf8'), {
  runScripts: 'dangerously',
  beforeParse(window) {
    // jsdom cannot load media metadata. FFmpeg verifies the real frames below.
    const media = window.HTMLMediaElement.prototype;
    media.pause = () => {};
    Object.defineProperty(media, 'readyState', {get() {return 4}});
    Object.defineProperty(media, 'duration', {get() {return this.id === 'v0' ? 8 : 9}});
  },
});
const doc = dom.window.document;
const el = selector => doc.querySelector(selector);
assert.equal(el('h1').textContent, 'Which attempt do you mean?');
assert.equal(doc.querySelectorAll('#choices button').length, 2);
el('#choices button:nth-child(2)').click();
assert.equal(el('h1').textContent, 'Changed screen');
assert.equal(el('#choices button:nth-child(2)').getAttribute('aria-pressed'), 'true');
const players = [el('#v0'), el('#v1')];
const seekTimes = () => players.map(player => player.currentTime);
assert.deepEqual(seekTimes(), [6, 6]);
const report = JSON.parse(el('#result').textContent);
for (const [i, player] of players.entries()) {
  const bytes = Buffer.from(player.src.split(',')[1], 'base64');
  assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'), report.inputs[i].sha256);
  const result = spawnSync('ffmpeg', [
    '-v', 'error', '-threads', '2', '-i', 'pipe:0', '-ss', String(player.currentTime),
    '-frames:v', '1', '-filter_threads', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1',
  ], {input: bytes});
  assert.equal(result.status, 0);
  const [w, h] = report.inputs[i].size;
  assert.equal(result.stdout.length, w * h * 3);
}
el('#choices button').click();
assert.deepEqual(seekTimes(), [2, 3]);
const receipt = {
  engine: 'jsdom / FFmpeg', selected_attempts_tested: [2, 1], seek_times_s: [[6, 6], [2, 3]],
  decoded_both_embedded_mp4_at_second_attempt: true, standalone_input_hashes_match: true,
  scope: 'DOM choices, seek requests and FFmpeg decoding. Browser layout and synchronized playback are outside this check.',
};
fs.writeFileSync(path.join(path.dirname(fixture), 'viewer-check.json'), JSON.stringify(receipt, null, 2) + '\n');
console.log('Two DOM choices and decoding of both embedded MP4s passed.');
