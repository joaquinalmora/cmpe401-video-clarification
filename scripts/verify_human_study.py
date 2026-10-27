"""Repeatable synthetic browser QA. Never fills human-mode answers.

Run fixture, serve it on 4015, then browser --url http://127.0.0.1:4015.
Use browser --url http://127.0.0.1:4014 --real for prepared-media smoke QA.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from clarify_video.human_study import ROOT, NAME, public_case, validate_export, read
from clarify_video.data import write_json, digest
from clarify_video.policy import FEATURES, apply_policy
from clarify_video.interaction import select_choices


def fixture():
    import shutil
    dest=ROOT/'outputs'/NAME/'qa-site';dest.mkdir(parents=True,exist_ok=True)
    (dest/'media').mkdir(exist_ok=True);(dest/'thumbs').mkdir(exist_ok=True)
    for source in (ROOT/'web/study').iterdir():
        if source.is_file():shutil.copy2(source,dest/source.name)
    video=dest/'media/synthetic.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=15',
                    '-t','12','-c:v','libx264','-pix_fmt','yuv420p','-y',str(video)],check=True)
    scenarios=[('practice_answer','answer'),('practice_choice','ask'),('short_choice','ask'),
               ('direct','answer'),('gap_high','answer'),('gap_low','ask'),('learned_low','answer'),('learned_high','ask')]
    cases=[]
    for i,(scenario,expected) in enumerate(scenarios):
        role='practice' if i<3 else 'study';case_id=f'P{i+1:02}' if i<3 else f'S{i-2:02}'
        candidates=[dict(start=0.,end=10.,score=.8),dict(start=2.,end=12.,score=.5 if scenario=='gap_high' else .78)]
        if scenario=='short_choice':candidates=[dict(start=0.,end=2.,score=.8),dict(start=4.,end=6.,score=.7)]
        model={'feature_names':FEATURES,'localizer_checkpoint_sha256':'qa','threshold':.75,
               'mean':[0]*len(FEATURES),'scale':[1]*len(FEATURES),'weights':[0]*len(FEATURES),
               'bias':10 if scenario=='learned_high' else -10}
        prediction={'candidates':candidates,'duration':12.,'checkpoint_sha256':'qa'}
        choices=select_choices(candidates);decision=apply_policy(model,prediction)
        ask=scenario in ['practice_choice','short_choice'] or (scenario.startswith('gap_') and choices[0]['score']-choices[1]['score']<.08) or (scenario.startswith('learned_') and decision['ask'])
        action='ask' if ask else 'answer';assert action==expected
        c=public_case(dict(case_id=case_id,role=role,action=action,query='Synthetic QA exercise: inspect the moving test pattern.',duration=12.,choices=choices))
        c['media_url']='media/synthetic.mp4'
        for choice in c['choices']:
            for window,thumbnail in zip(choice['previews'],choice['thumbnails']):
                subprocess.run(['ffmpeg','-v','error','-ss',str(sum(window)/2),'-i',str(video),'-frames:v','1','-y',str(dest/thumbnail)],check=True)
        cases.append(c)
    data={'schema_version':1,'run_id':NAME+'-qa-fixture','qa_fixture':True,'cases':cases,'unavailable_cases':0}
    data['revision']=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    write_json(dest/'data.json',data)
    write_json(ROOT/'reports'/NAME/'qa-scenarios.json',{'label_source':'qa_synthetic','scenarios':scenarios,'payload_sha256':digest(dest/'data.json')})
    print('Synthetic fixture ready; no human responses created.')


def browser(url,real=False):
    session='video-study-real-qa' if real else 'video-study-fixture-qa'
    folder=ROOT/'outputs'/NAME/('real-browser-qa' if real else 'fixture-browser-qa');folder.mkdir(parents=True,exist_ok=True)
    events=[]
    def command(*args):
        result=subprocess.run(['agent-browser','--session',session,'--json',*args],capture_output=True,text=True,check=True)
        value=json.loads(result.stdout)
        if not value.get('success',True):raise AssertionError(value)
        return value.get('data',value)
    def evaluate(js):
        if js.startswith('await new Promise'):
            first,last=js.split(';',1);js='(async()=>{'+first+';return ('+last+');})()'
        elif js.startswith('await '):js='(async()=>('+js+'))()'
        value=command('eval',js)
        return value.get('result',value) if isinstance(value,dict) else value
    def check(name,js):
        value=evaluate(js);assert value is True,(name,value);events.append(name)
    def click(css):command('click',css)
    command('open',url+'/?mode=qa')
    evaluate("Object.keys(localStorage).filter(k=>k.startsWith('cmpe401-study:')&&k.endsWith(':qa')).forEach(k=>localStorage.removeItem(k))")
    command('reload');command('wait','#begin')
    payload=evaluate("await (await fetch('data.json')).json()")
    check('All prepared media support range seeking',"(async()=>{const d=await(await fetch('data.json')).json();for(const c of d.cases){const r=await fetch(c.media_url,{headers:{Range:'bytes=0-31'}});if(r.status!==206||(await r.arrayBuffer()).byteLength!==32)return false;}return true})()")
    check('All prepared thumbnails load',"(async()=>{const d=await(await fetch('data.json')).json();for(const c of d.cases){for(const x of c.choices){for(const t of x.thumbnails){const img=new Image();img.src=t;await img.decode();if(!img.naturalWidth)return false;}}}return true})()")
    check('No human responses in isolated QA browser',"Object.keys(localStorage).every(k=>!k.endsWith(':human'))")
    (folder/'intro-snapshot.json').write_text(json.dumps(command('snapshot','-i'),indent=2))
    command('set','viewport','1280','900');command('screenshot',str(folder/'intro.png'),'--full')
    click('#begin');check('Practice starts before study',"document.querySelector('.eyebrow').textContent.startsWith('Practice 1')")
    count=min(2,len(payload['cases'])) if real else len(payload['cases'])
    for i,c in enumerate(payload['cases'][:count]):
        click('#start');command('wait','video')
        command('snapshot','-i')
        check('Offered card count '+c['case_id'],f"document.querySelectorAll('.card').length==={len(c['choices'])}")
        check('Media metadata '+c['case_id'],"await Promise.all([...document.querySelectorAll('video')].map(v=>new Promise((resolve,reject)=>{if(v.readyState>=1)return resolve(true);v.addEventListener('loadedmetadata',()=>resolve(true),{once:true});v.addEventListener('error',()=>reject(Error('media error')),{once:true});setTimeout(()=>reject(Error('metadata timeout')),15000)}))).then(v=>v.every(Boolean))")
        if i==1:
            command('screenshot',str(folder/'choices-desktop.png'),'--full')
            command('set','viewport','390','844');command('screenshot',str(folder/'choices-mobile.png'),'--full')
            check('Choice layout has no horizontal overflow',"document.documentElement.scrollWidth<=innerWidth")
            command('set','viewport','1280','900')
        if i==0:
            command('screenshot',str(folder/'case-desktop.png'),'--full')
            command('set','viewport','390','844');command('screenshot',str(folder/'case-mobile.png'),'--full')
            check('Narrow viewport has no horizontal overflow',"document.documentElement.scrollWidth<=innerWidth")
            command('set','viewport','1280','900')
            for p in range(len(c['choices'][0]['previews'])):
                click(f'.preview[data-choice="A"][data-preview="{p}"]')
                check(f'Preview {p} starts at correct interval',f"await new Promise(r=>setTimeout(r,180));Math.abs(document.querySelector('video').currentTime-{c['choices'][0]['previews'][p][0]})<1.5")
            click('.full[data-choice="A"]')
            check('Full playback advances',"await new Promise(r=>setTimeout(r,350));!document.querySelector('video').paused&&document.querySelector('video').currentTime>0")
            click('input[name="choice"][value="unsure"]');click('input[name="clarity"][value="unclear"]')
            click('#pause');check('Pause hides request and video',"document.querySelectorAll('video').length===0")
            before=evaluate("Object.values(JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k=>k.endsWith(':qa')))).records)[0].active_ms")
            command('reload');command('wait','#start')
            after=evaluate("Object.values(JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k=>k.endsWith(':qa')))).records)[0].active_ms")
            assert before==after;events.append('Paused time preserved across reload')
            click('#start');check('Draft selection restored',"document.querySelector('input[name=choice]:checked').value==='unsure'&&document.querySelector('input[name=clarity]:checked').value==='unclear'")
            check('Background hides and pauses',"(()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'));delete document.hidden;return document.querySelectorAll('video').length===0})()")
            click('#start')
        else:
            click('input[name="choice"][value="neither"]');click('input[name="clarity"][value="clear"]')
        click('button[type="submit"]')
        check('Saved response locked '+c['case_id'],"document.querySelectorAll('input').length===0&&document.body.innerText.includes('Response saved.')")
        if i==0:
            command('reload');command('wait','#start')
            check('Reload advances past locked practice',"document.querySelector('.eyebrow').textContent.startsWith('Practice 2')")
        else:click('#next')
    if not real:
        check('All synthetic cases completed',"document.body.innerText.includes('Your answers are saved.')")
        command('screenshot',str(folder/'completed.png'),'--full')
    evaluate("window.__exportText=null;const original=URL.createObjectURL;URL.createObjectURL=function(blob){blob.text().then(t=>window.__exportText=t);return original.call(this,blob)}")
    click('#export')
    exported=evaluate("await new Promise(r=>setTimeout(r,100));JSON.parse(window.__exportText)")
    assert exported['label_source']=='qa_synthetic'
    validated=validate_export(exported,payload,allow_qa=True)
    try:validate_export(exported,payload)
    except ValueError:events.append('Backend rejects QA as human answers')
    else:raise AssertionError('QA accepted as human')
    check('Human storage remains empty',"Object.keys(localStorage).every(k=>!k.endsWith(':human'))")
    check('No visible load/save error',"document.querySelector('#error').hidden")
    errors=command('errors');assert not errors.get('errors'),errors
    write_json(folder/'synthetic-answers.json',exported)
    write_json(folder/'result.json',{'status':'passed','mode':'qa_synthetic','checks':events,'export_validation':validated,'browser_errors':errors,
                                   'public_payload_revision':payload['revision'],'script_sha256':digest(Path(__file__))})
    command('close')
    print(json.dumps({'status':'passed','checks':len(events),'result':str(folder/'result.json')}))



def audit():
    from clarify_video.human_study import prepare, audit_collection, select_study, CONFIG
    manifest=prepare();folder=ROOT/'reports'/NAME;result=read(folder/'collection.json')
    checks=audit_collection(manifest,result)
    model=read(ROOT/'outputs/policy-followup-v2/policy.json')
    for row in result['rows']:
        decision=apply_policy(model,row);choices=select_choices(row['candidates']);arm=row['condition']
        ask=len(choices)>1 and (arm=='practice_choice' or (arm=='gap' and choices[0]['score']-choices[1]['score']<.08) or (arm=='learned' and decision['ask']))
        assert row['action']==('ask' if ask else 'answer')
        assert abs(row['probability']-decision['probability'])<1e-12
    def sha(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',', ':'),allow_nan=False).encode()).hexdigest()
    identity={'manifest_sha256':digest(folder/'manifest.json'),'collector_sha256':digest(ROOT/'src/clarify_video/durable_collection.py'),'study_code_sha256':digest(ROOT/'src/clarify_video/human_study.py')}
    assert result['identity_sha256']==sha(identity)
    assert result['planned_sha256']==sha(manifest['cases'])
    assert result['config_sha256']==sha(CONFIG)
    train=[json.loads(x) for x in (ROOT/'vendor/moment_detr/data/highlight_train_release.jsonl').read_text().splitlines()]
    validation=[json.loads(x) for x in (ROOT/'vendor/moment_detr/data/highlight_val_release.jsonl').read_text().splitlines()]
    repeated=select_study(train,validation,set(manifest['excluded_sources']))
    for expected,actual in zip(repeated,manifest['cases']):
        assert all(expected[k]==actual[k] for k in expected)
    assert len(repeated)==len(manifest['cases'])
    checks.update(status='passed',source_selection_reproduced=True,all_policy_actions_recomputed=True,collection_identity_verified=True)
    write_json(folder/'integrity-audit.json',checks)
    print('Collection identity, source selection, policy actions and media integrity verified.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['fixture','browser','audit']);parser.add_argument('--url',default='http://127.0.0.1:4015');parser.add_argument('--real',action='store_true')
    args=parser.parse_args()
    if args.stage=='fixture':fixture()
    elif args.stage=='audit':audit()
    else:browser(args.url,args.real)
