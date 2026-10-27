/* Browser launch is unavailable here. Exercise the real exported presenter in
 * fresh Node processes; this does not claim layout or browser interaction QA.
 * Failure modes: null selected before a reply; stale selected result after an
 * unresolved/cancelled search; repeat reply controls after completion; budget
 * failures hidden as success; confusing requested calls with completed work. */
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdir,writeFile} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';

const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/studio');
const output=resolve(process.argv[2]);await mkdir(output,{recursive:false});
const checks=[];
const shown={start:4,end:6,score:.8};
const base={id:'fixture-1',status:'awaiting_reply',shown,selected:null,reply:null,reason:'',query:'A light flashes',metrics:{wall_seconds:.4,peak_rss_bytes:1000000,completed_workers:1},retrieval_calls:1,recovery_attempts:0,events:[]};
function view(value){
 const code=`import {describeSession} from ${JSON.stringify(pathToFileURL(resolve(root,'app.mjs')).href)};console.log(JSON.stringify(describeSession(${JSON.stringify(value)})));`;
 const result=spawnSync(process.execPath,['--input-type=module','-e',code],{encoding:'utf8'});
 assert.equal(result.status,0,result.stderr);
 return JSON.parse(result.stdout);
}
try{
 let result=view(base);
 assert.deepEqual(result.window,shown);assert.equal(result.rangeLabel,'0:04 to 0:06');assert.equal(result.showReplies,true);assert.equal(result.canCancel,true);
 checks.push('Initial result uses shown interval while selected is null');
 result=view({...base,status:'searching_again',region:[6,12],reply:'later',retrieval_calls:2});
 assert.equal(result.showReplies,false);assert.equal(result.busy,true);assert.equal(result.canCancel,true);assert.equal(result.label,'Searching again');
 checks.push('Recovery is busy and prevents repeated answers while remaining cancellable');
 result=view({...base,status:'complete',selected:{start:8,end:10,score:.9},reply:'later',recovery_attempts:1});
 assert.equal(result.rangeLabel,'0:08 to 0:10');assert.equal(result.showReplies,false);assert.equal(result.canCancel,false);assert.equal(result.label,'Result ready');
 checks.push('Completed recovery shows the new interval with no further reply');
 result=view({...base,status:'unresolved',reason:'no_compatible_candidate'});
 assert.equal(result.window,null);assert.equal(result.label,'No compatible result');assert.equal(result.canCancel,false);assert.match(result.description,/different query|new search/i);
 checks.push('Unresolved result never silently reuses the initial selected moment');
 result=view({...base,status:'cancelled',selected:shown});
 assert.equal(result.window,null);assert.equal(result.busy,false);assert.equal(result.showReplies,false);
 checks.push('Cancellation clears result playback and further refinement');
 result=view({...base,status:'failed',error:'The worker stopped at its time limit.'});
 assert.equal(result.label,'Search stopped');assert.equal(result.window,null);assert.match(result.description,/time limit/);
 checks.push('Failed worker remains an explicit failure with actionable text');
 result=view({...base,status:'complete',selected:shown,reply:'unsure',reason:'unsure_kept_initial'});
 assert.match(result.description,/kept|unchanged/i);assert.deepEqual(result.window,shown);
 checks.push('Unsure keeps the original result without claiming confirmation');
 await writeFile(resolve(output,'receipt.json'),JSON.stringify({status:'passed',checks,scope:'UI presenter subprocess checks; browser and media playback not verified',synthetic_only:true},null,2));
 console.log(JSON.stringify({status:'passed',checks:checks.length}));
}catch(error){await writeFile(resolve(output,'failure.json'),JSON.stringify({status:'failed',checks,message:error.message},null,2));throw error;}
