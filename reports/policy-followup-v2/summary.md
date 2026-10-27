# Frozen policy follow-up — results

Held out from this policy workflow; official-training sources potentially seen during upstream localizer training. Ideal-answer simulator, not human benefit.

Development audit: {"first_correct": 132, "unrepairable": 7, "repairable": 11}.
Frozen learned threshold: 0.75; tuned gap: 0.02. Coefficients and scaler unchanged.

Evaluation categories: {"first_correct": 83, "repairable": 13, "unrepairable": 4}.
Evaluation completion: 100.0%; minimum support gate: True.

| Policy | Matches/completed | Questions | Rescues | Utility |
| --- | ---: | ---: | ---: | ---: |
| direct | 83/100 | 0 | 0 | 0.8300 |
| always | 96/100 | 100 | 13 | 0.9100 |
| fixed_gap | 96/100 | 45 | 13 | 0.9375 |
| dev_tuned_gap | 95/100 | 34 | 12 | 0.9330 |
| original_learned | 83/100 | 0 | 0 | 0.8300 |
| learned | 93/100 | 26 | 10 | 0.9170 |

Learned minus direct utility: 0.0870; paired source-bootstrap 95% percentile interval [0.03748749999999999, 0.1445].

Cumulative media payload: 2,792,110,954 bytes; active collection: 1404.12 seconds.

Failures remain in dev.json and evaluation.json and are never replaced. Full comparisons, bootstrap intervals, and planned-query coverage are in results.json.

The selected operating point is fixed before evaluation. This experiment does not establish human clarification benefit, preview validity, or generalization to sources unseen during upstream localizer training. No production/review UI was switched to this policy.

Reproduce without new downloads or threshold changes: `.venv/bin/python scripts/run_followup.py reproduce`. Local retained media are required for the integrity audit.
