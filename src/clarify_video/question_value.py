"""Synthetic decision value under an assumed categorical response channel.

Weights describe an assumed finite hypothesis distribution, not calibrated
probabilities or empirical performance. Actions and hypotheses share intervals.
"""
import math
from .feedback_protocol import relation, valid_window
from .metrics import temporal_iou

REPLIES = ('earlier', 'later', 'overlap', 'unsure')
TOLERANCE = 1e-12


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('Expected a finite number')
    return float(value)


def _validate(method):
    if set(method) != {'duration', 'shown', 'candidates', 'informative_weight', 'unsure_probability', 'question_cost'}:
        raise ValueError('Unexpected or missing method fields')
    duration = _number(method['duration'])
    if duration <= 0: raise ValueError('Duration must be positive')
    shown = [_number(x) for x in method['shown']]
    valid_window(shown, duration)
    candidates = method['candidates']
    if not 1 <= len(candidates) <= 10: raise ValueError('Need one to ten candidates')
    windows, weights = [], []
    for candidate in candidates:
        if set(candidate) != {'start', 'end', 'weight'}: raise ValueError('Unexpected candidate fields')
        window = [_number(candidate['start']), _number(candidate['end'])]
        valid_window(window, duration)
        weight = _number(candidate['weight'])
        if weight < 0: raise ValueError('Weights must be nonnegative')
        windows.append(window); weights.append(weight)
    total = math.fsum(weights)
    if not math.isfinite(total) or total <= 0: raise ValueError('Need finite positive total weight')
    if shown != windows[0]: raise ValueError('Shown must equal the first fixed candidate')
    rho, unsure, cost = [_number(method[k]) for k in ('informative_weight', 'unsure_probability', 'question_cost')]
    if not 0 <= rho <= 1 or not 0 <= unsure <= 1 or cost < 0:
        raise ValueError('Invalid channel or cost')
    return windows, [w/total for w in weights], shown, rho, unsure, cost


def plan(method):
    """Enumerate every reply before observing an answer; select by temporal IoU."""
    windows, prior, shown, rho, unsure, cost = _validate(method)
    utility = [[float(temporal_iou(a,t) >= .5) for t in windows] for a in windows]
    values = [math.fsum(p*h for p,h in zip(prior,row)) for row in utility]
    baseline = max(values)
    action = values.index(baseline)
    decisions, contributions, identity = {}, [], []
    for reply in REPLIES:
        likelihood = [unsure if reply == 'unsure' else
                      (1-unsure)*(rho*(relation(t,shown)==reply)+(1-rho)/3)
                      for t in windows]
        joint = [p*l for p,l in zip(prior, likelihood)]
        evidence = math.fsum(joint)
        action_values = [math.fsum(p*h for p,h in zip(joint,row)) for row in utility]
        best = max(action_values)
        contributions.append(best)
        identity.append(max(joint))
        decisions[reply] = dict(probability=evidence,
            status='defined' if evidence > 0 else 'model_mismatch',
            posterior=[p/evidence for p in joint] if evidence > 0 else None,
            action=action_values.index(best) if evidence > 0 else None)
    after = math.fsum(contributions)
    information = after-baseline
    net = information-cost
    return dict(prior_value=baseline, expected_after_question=after,
        information_value=information, net_value=net, ask=net>TOLERANCE,
        no_question_action=action, conditional_category_accuracy=(1+2*rho)/3,
        reply_decisions=decisions, numerical_tolerance=TOLERANCE,
        identity_information_value=math.fsum(identity)-max(prior),
        scope='synthetic_assumed_channel_no_empirical_performance_claim',
        assumptions=['Weights are assumed hypothesis masses, not calibrated probabilities.',
                     'The same fixed temporal action space is used before and after asking.',
                     'Unsure is independent of the hypothesis; zero evidence refuses interpretation.',
                     'Identity utility is diagnostic only; policy uses IoU >= 0.5.'])


def interpret_reply(method, reply):
    """Interpret an actual reply without inventing mass for unsupported answers."""
    if reply not in REPLIES: raise ValueError('Unknown reply')
    return plan(method)['reply_decisions'][reply]
