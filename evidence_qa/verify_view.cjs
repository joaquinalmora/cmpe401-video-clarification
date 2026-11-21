/* Check the runnable source HTML, its seek behavior and its embedded original MP4. */
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {JSDOM} = require(process.env.JSDOM_MODULE || 'jsdom');
const report = process.argv[2];
if (!report) throw new Error('Pass the path to a generated QA report with two evidence intervals.');
const dom = new JSDOM(fs.readFileSync(report,'utf8'),{
  runScripts:'dangerously',
  beforeParse(window) {
    // The DOM engine has no native decoder. FFmpeg independently decodes the selected interval.
    const proto = window.HTMLMediaElement.prototype;
    proto.pause=()=>{};
    proto.play=()=>Promise.resolve();
    Object.defineProperty(proto,'readyState',{get:()=>4});
  },
});
const el=id=>dom.window.document.getElementById(id);
const result=JSON.parse(el('result').textContent);
const video=el('video');
const bytes=Buffer.from(video.src.split(',')[1],'base64');
assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),result.input_sha256);
const checks=[];
for (const pass of ['coarse','refined']) {
  el(pass).click();
  const p=result[pass], [start,end]=p.evidence_s;
  assert.equal(el(pass).getAttribute('aria-pressed'),'true');
  assert.equal(el('ans').textContent,p.answer);
  assert.equal(el('choices').children[p.answer_index].getAttribute('aria-current'),'true');
  assert.equal(video.currentTime,start);
  el('play').click();
  const t=(start+end)/2;
  const decode=spawnSync('ffmpeg',['-v','error','-threads','2','-i','pipe:0','-ss',String(t),
    '-frames:v','1','-filter_threads','1','-vf','scale=16:16','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],{input:bytes});
  assert.equal(decode.status,0);
  assert.equal(decode.stdout.length,16*16*3);
  checks.push({pass,seek_s:start,frame_decoded_at_s:t,decoded_rgb_sha256:crypto.createHash('sha256').update(decode.stdout).digest('hex')});
}
const receipt={engine:'jsdom + FFmpeg',source_bytes_validated:true,checks,
  scope:'DOM interaction and actual embedded MP4 decoding verified separately; no graphical browser available for visual layout or playback checks.'};
fs.writeFileSync(path.join(path.dirname(report),'viewer-receipt.json'),JSON.stringify(receipt,null,2)+'\n');
console.log(JSON.stringify(receipt));
