"""Render every frozen setting; no planning, labels, fitting or selection.

From this report directory:
MPLCONFIGDIR=/tmp/cmpe401-mpl python3 -B render_grid.py
Requires Matplotlib (verified with the shared time-series environment).
"""
import csv
import itertools
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
RHOS = (0., .5, 1.)
UNSURES = (0., .25, 1.)
COSTS = (0., .05, .2)
POLICIES = ('temporal', 'never', 'always', 'identity_diagnostic')
CHANNELS = list(itertools.product(RHOS, UNSURES))
with (HERE / 'aggregate-grid.csv').open(newline='') as stream:
    rows = list(csv.DictReader(stream))
assert len(rows) == 972
lookup = {(r['policy'], float(r['cost']), float(r['assumed_rho']),
           float(r['assumed_unsure']), float(r['actual_rho']),
           float(r['actual_unsure'])): float(r['actual_incremental_utility'])
          for r in rows}
assert len(lookup) == 972
limit = max(abs(value) for value in lookup.values())
labels = [f'{rho:g}/{unsure:g}' for rho, unsure in CHANNELS]
fig, axes = plt.subplots(4, 3, figsize=(15, 16), constrained_layout=True)
for row, policy in enumerate(POLICIES):
    for col, cost in enumerate(COSTS):
        values = [[lookup[policy, cost, rho, unsure, arho, aunsure]
                   for arho, aunsure in CHANNELS]
                  for rho, unsure in CHANNELS]
        ax = axes[row, col]
        image = ax.imshow(values, vmin=-limit, vmax=limit, cmap='RdBu', aspect='equal')
        ax.set_title(f'{policy.replace("_", " ")} | cost={cost:g}', fontsize=11)
        ax.set_xticks(range(9), labels, rotation=90, fontsize=8)
        ax.set_yticks(range(9), labels, fontsize=8)
        ax.set_xlabel('Simulated actual rho / unsure probability', fontsize=9)
        ax.set_ylabel('Assumed rho / unsure probability', fontsize=9)
fig.colorbar(image, ax=axes, shrink=.6, label='Expected utility increment versus common never-ask decoder')
fig.suptitle('Full TRAIN-only hypothetical reply audit: all 243 settings × 4 policies\n'
             '70 reused fitting sources / 140 intents; no setting selected; no human or generalization claim', fontsize=14)
output = HERE / 'full-grid.png'
if output.exists():
    raise FileExistsError('Preserve the existing figure; use a fresh report copy to rebuild')
fig.savefig(output, dpi=140)
plt.close(fig)
print(f'Rendered all {len(lookup)} policy cells to {output}')
