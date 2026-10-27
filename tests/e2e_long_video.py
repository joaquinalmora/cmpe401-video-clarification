"""Synthetic process proof for target-free long-video planning and replay.

Failure cases: leakage in planning fields; wrong source/query/index/request;
out-of-window timestamps; cross-window score promotion; duplicate origins;
early/repeated replies; reused claims; failed/cancelled calls; edited state or
event chains; overwritten outputs. No media/model/annotation is an input.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts/long_video.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    checks = []

    def invoke(name, command, data, *extra, success=True):
        source, destination = output / (name + '-input.json'), output / (name + '.json')
        source.write_text(json.dumps(data, allow_nan=False) + '\n')
        before = hashlib.sha256(source.read_bytes()).hexdigest()
        cmd = [sys.executable, '-I', '-B', str(CLI), command, '--input', str(source),
               '--output', str(destination), *extra]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15,
                              env=os.environ | {'PYTHONDONTWRITEBYTECODE': '1'})
        (output / (name + '.log')).write_text(proc.stdout + proc.stderr)
        assert (proc.returncode == 0) == success, proc.stdout + proc.stderr
        assert hashlib.sha256(source.read_bytes()).hexdigest() == before
        if not success:
            assert not destination.exists()
            return
        return json.loads(destination.read_text())

    query = 'Find a person opening the door'
    index = dict(scope='long-video-coarse-relevance-v1', source_id='synthetic-300',
                 video_sha256='a' * 64, duration=300, query_sha256=hashlib.sha256(query.encode()).hexdigest(),
                 encoder_sha256='c' * 64, recipe='window150-stride120-v1',
                 entries=[dict(window_id=i, relevance=x) for i, x in enumerate([.2, .9, .8])])
    request = dict(source_id='synthetic-300', video_sha256='a' * 64, duration=300,
                   query=query, checkpoint_sha256='b' * 64, method='coarse', call_budget=2,
                   coarse_index=index)
    trace = invoke('coarse', 'plan', request)
    assert trace['state']['windows'] == [[0, 150], [120, 270], [240, 300]]
    assert [r['window_id'] for r in trace['state']['requests']] == [1, 2]
    assert trace['state']['coverage']['completed_seconds'] == 0
    assert trace['state']['coverage']['unsearched_regions'] == [[0, 300]]
    replayed = invoke('plan-replay', 'replay', trace)
    assert replayed['state'] == trace['state'] and replayed['real_model_calls'] == 0
    uniform = dict(request, method='uniform'); del uniform['coarse_index']
    planned = invoke('uniform', 'plan', uniform)
    assert [r['window_id'] for r in planned['state']['requests']] == [0, 2]
    checks.append('300-second coarse and uniform plans, immutable inputs and isolated pure replay')

    def event(name, previous, kind, payload, success=True):
        path = output / (name + '-payload.json')
        path.write_text(json.dumps(payload, allow_nan=False) + '\n')
        return invoke(name, 'transition', previous, '--event', kind, '--payload', str(path), success=success)

    trace = event('claim-first', trace, 'claim', {'window_id': 1})
    assert trace['state']['calls']['claimed'] == 1
    first = dict(window_id=1, request_sha256=trace['state']['requests'][0]['request_sha256'],
                 candidates=[dict(start=20, end=30, score=.2), dict(start=29, end=31, score=.15),
                             dict(start=120, end=130, score=.1)])
    trace = event('result-first', trace, 'result', first)
    assert trace['state']['status'] == 'ready' and trace['state']['selected'] is None
    trace = event('claim-second', trace, 'claim', {'window_id': 2})
    second = dict(window_id=2, request_sha256=trace['state']['requests'][1]['request_sha256'],
                  candidates=[dict(start=0, end=10, score=.99), dict(start=59, end=60, score=.5)])
    trace = event('result-second', trace, 'result', second)
    assert trace['state']['status'] == 'awaiting_reply'
    assert trace['state']['shown']['start'] == 140 and trace['state']['shown']['end'] == 150
    pool = trace['state']['candidates']
    assert [(c['start'], c['end']) for c in pool] == [(140,150),(149,151),(240,250),(299,300)]
    assert len(pool[2]['origins']) == 2 and [o['score'] for o in pool[2]['origins']] == [.1,.99]
    assert trace['state']['coverage']['searched_union'] == [[120,300]]
    assert trace['state']['coverage']['completed_seconds'] == 180
    assert trace['state']['coverage']['completed_window_seconds'] == 210
    assert trace['state']['coverage']['unsearched_regions'] == [[0,120]]
    checks.append('claimed windows map globally once, retain overlap and exact duplicate origins without cross-window score fusion')
    final = event('reply-later', trace, 'reply', {'reply': 'later'})
    assert final['state']['selected']['start'] == 240 and final['state']['calls']['claimed'] == 2
    earlier = event('reply-earlier', trace, 'reply', {'reply': 'earlier'})
    assert earlier['state']['status'] == 'unresolved' and earlier['state']['selected'] is None
    unsure = event('reply-unsure', trace, 'reply', {'reply': 'unsure'})
    assert unsure['state']['selected'] == trace['state']['shown']
    assert invoke('completed-replay', 'replay', final)['state'] == final['state']
    for number, identifier in enumerate([0, 2]):
        planned = event('uniform-claim-' + str(number), planned, 'claim', {'window_id': identifier})
        planned = event('uniform-result-' + str(number), planned, 'result',
                        dict(window_id=identifier, request_sha256=planned['state']['requests'][number]['request_sha256'],
                             candidates=[dict(start=0, end=1, score=.5)]))
    assert planned['state']['coverage']['completed_seconds'] == 210
    assert planned['state']['coverage']['unsearched_regions'] == [[150,240]]
    checks.append('one global categorical reply filters fixed candidates, unsure retains shown, and replay reproduces coverage and selection')
    outstanding = json.loads((output / 'claim-second.json').read_text())
    failed = event('failed-second', outstanding, 'fail',
                   dict(window_id=2, request_sha256=second['request_sha256'], reason='Synthetic retrieval failure'))
    assert failed['state']['status'] == 'failed' and failed['state']['selected'] is None
    assert failed['state']['calls'] == dict(requested=2, claimed=2, completed=1, failed=1, cancelled=0)
    assert failed['state']['coverage']['unsearched_regions'] == [[0,120],[270,300]]
    event('no-failed-retry', failed, 'claim', {'window_id':2}, success=False)
    cancelled = event('cancel-running', outstanding, 'cancel', {})
    assert cancelled['state']['calls']['cancelled'] == 1 and cancelled['state']['selected'] is None
    initial = invoke('cancel-plan', 'plan', request)
    cancelled = event('cancel-before-claim', initial, 'cancel', {})
    assert cancelled['state']['calls']['claimed'] == 0
    assert all(r['status'] == 'not_attempted' for r in cancelled['state']['requests'])
    finished = event('finish-without-reply', trace, 'finish', {})
    assert finished['state']['status'] == 'complete' and finished['state']['reply'] is None
    assert invoke('failure-replay', 'replay', failed)['state'] == failed['state']
    checks.append('failed and cancelled claims stay charged, terminal results remain unavailable, and retries are refused')

    for name, change in [('target', {'target':[1,2]}), ('bool-budget', {'call_budget':True}),
                         ('duration-limit', {'duration':301}), ('small-duration', {'duration':150}),
                         ('excess-budget', {'call_budget':4})]:
        invoke('deny-' + name, 'plan', request | change, success=False)
    for key in ['source_id','video_sha256','query_sha256','recipe']:
        wrong = copy.deepcopy(request)
        wrong['coarse_index'][key] = 'wrong'
        invoke('deny-index-' + key, 'plan', wrong, success=False)
    for name, entries in [('missing', index['entries'][:2]),
                           ('duplicate', [index['entries'][0]] * 3),
                           ('foreign', index['entries'][:2] + [dict(window_id=3,relevance=.8)])]:
        wrong = copy.deepcopy(request); wrong['coarse_index']['entries'] = entries
        invoke('deny-index-' + name, 'plan', wrong, success=False)
    event('deny-early-reply', initial, 'reply', {'reply':'later'}, success=False)
    event('deny-boolean-claim', initial, 'claim', {'window_id':True}, success=False)
    event('deny-unsolicited-result', initial, 'result', first, success=False)
    event('deny-repeated-reply', final, 'reply', {'reply':'later'}, success=False)
    event('deny-repeated-result', trace, 'result', second, success=False)
    event('deny-foreign-result', outstanding, 'result', second | {'request_sha256':'f'*64}, success=False)
    event('deny-window-overrun', outstanding, 'result', second | {'candidates':[dict(start=59,end=61,score=.5)]}, success=False)
    event('deny-candidate-target', outstanding, 'result', second | {'candidates':[dict(start=0,end=10,score=.5,target=True)]}, success=False)
    edited = copy.deepcopy(final); edited['state']['selected']['start'] = 0
    invoke('deny-state-edit', 'replay', edited, success=False)
    edited = copy.deepcopy(final); edited['events'][1]['payload']['candidates'][0]['end'] = 31
    invoke('deny-event-edit', 'replay', edited, success=False)
    for name, raw in [('duplicate-json', '{"method":"uniform","method":"coarse"}'),
                      ('nonfinite', json.dumps(request).replace('0.9', 'NaN'))]:
        source, dest = output / (name + '-raw.json'), output / (name + '-rejected.json')
        source.write_text(raw)
        proc = subprocess.run([sys.executable,'-I','-B',str(CLI),'plan','--input',str(source),'--output',str(dest)],capture_output=True,text=True,timeout=15)
        (output/(name+'.log')).write_text(proc.stdout+proc.stderr)
        assert proc.returncode != 0 and not dest.exists()
    old = (output/'coarse.json').read_bytes()
    proc = subprocess.run([sys.executable,'-I','-B',str(CLI),'plan','--input',str(output/'coarse-input.json'),'--output',str(output/'coarse.json')],capture_output=True,text=True,timeout=15)
    assert proc.returncode != 0 and (output/'coarse.json').read_bytes() == old
    checks.append('boundary process cases refuse privileged fields, foreign identities, illegal transitions, nonfinite/duplicate JSON, tampering and overwrite')
    receipt = dict(status='passed', checks=checks, synthetic_fixture=True, real_model_calls=0,
                   command=[sys.executable, '-B', str(Path(__file__).resolve()), '--output', str(output)])
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()), indent=2))
