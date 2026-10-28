# Offline three-policy comparison view, October 27, 2026

**Outcome:** a new self-contained page compares the three search policies on one video. Built from the real-model smoke run, it shows:
- the same 300 s prefix and question for every policy;
- the coarse CLIP relevance per window;
- which windows each policy searched, with its returned candidate spans on a shared timeline (click to play);
- logical cost per policy;
- the measured stages.

It runs **no inference**. It shows **no quality**, because the run has no ground-truth answers; that comparison is the Ego4D study.

![Desktop](desktop.png)

## What the real smoke-run page shows

- **Run:** CLIP and Moment-DETR ran on a generated 1080p30, 20-minute clip with the query "where was the cup 8?".
- **Coarse relevance is nearly tied** (W2 0.2099 > W0 0.2098 > W1 0.2097), so coarse-two picked W2 and W0: the same windows as uniform-two.
- **Cost:** coarse-two costs 42.4 s, uniform-two 36.1 s, exhaustive-three 50.5 s. Coarse guidance adds a 6.3 s scan; whether that scan buys better proposals is exactly the M4 question.
- **Caveat:** generated media has no natural events, so these numbers show behaviour and cost only.

## Verification

| Check | Result |
| --- | --- |
| Exporter process E2E (`tests/e2e_policy_comparison_export.py`, written first; one-source synthetic harness run) | 2/2 groups ([receipt](export-QA.json)) |
| Covered by the exporter E2E | pools equal the study path's coordinator pools for the locked plan record; windows equal the record; video is the bound prefix; deterministic bytes; **exporter works with the cohort directory unreadable**; refuses unfinished runs, failed sources and overwrites |
| Real browser (`tests/e2e_policy_comparison_view.mjs`: headless Brave, fresh profile, file URL) on the real smoke-run export | 8/8 ([receipt](browser-QA.json)) |
| Covered by the browser test | labels and question; rows match the record; timeline geometry; 300 s video decodes; candidate seek, play and stop; desktop and phone with no horizontal overflow; visible keyboard focus via Tab; no external requests, errors or storage access |
| Screenshots | [desktop](desktop.png) and [phone](phone.png), inspected; the candidate rendering was revised after inspection so overlapping spans read as density |
| `run.py test` | 62/62 OK |

The browser check ran inside the agent session this time. Earlier sessions recorded agent-side browser refusals, which did not recur, so no Terminal step was needed. The page is about 17 MB because it embeds the 288p prefix. Exported pages and media stay in ignored `outputs/`.

Reproduce with:
- `python -B scripts/export_policy_comparison.py --workspace <finished harness workspace> --source-number 0 --output outputs/<fresh>`
- `node tests/e2e_policy_comparison_view.mjs --html … --fixture … --output … --browser … --puppeteer …/puppeteer-core/lib/puppeteer/puppeteer-core.js`
