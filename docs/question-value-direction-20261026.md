# New direction: temporal decision value under imperfect replies

The user wants continued research on the open-scope personal project, beyond a completed submission candidate. Astra reviewed this direction on October 26 and approved synthetic implementation. It is a different question from improving the stopped frozen representation/readout family. That family's 3/48-versus-30/48 assessment, failed gates, closed 24-source cohort and all other historical outcomes remain unchanged.

**Question:** When does one temporal clarification improve decision utility under imperfect replies, and when does temporal overlap make uncertainty reduction irrelevant?

The initial contribution is validated decision logic and an analysis of its assumptions. Neither the Bayes/value-of-information machinery nor deciding when to clarify is claimed as a new algorithm. Synthetic performance under a matching prior/channel is largely guaranteed by construction. Interesting failure conditions include incorrect hypothesis weights, reply-model mismatch and an intended event outside the retrieved support.

## Alternatives considered

| Direction | Decision and evidence boundary |
| --- | --- |
| Temporal utility with hypothetical reply uncertainty | Implement now: analytical checks and a standalone synthetic simulator require no empirical access or new model |
| Larger/end-to-end representation | Defer: another substantial modeling decision lacks a currently justified fresh evaluation path; the exposed 24-source assessment cannot supply one |
| More proposal coverage | Defer: original-ten support was limited, but exhaustive TRAIN lattice support already failed to yield useful selection; coverage alone does not settle retrieval |
| Reply/support conflict and abstention | Include explicit zero-evidence refusal as a diagnostic; contradictory hypotheses do not prove video-level event absence |
| Different question anchors/formats | A possible future synthetic question-budget comparison; user effort or interface benefit needs separate evidence |

## Prior work and claim limits

| Primary source | Connection to this project |
| --- | --- |
| [Zhang and Choi, NAACL Findings 2025](https://aclanthology.org/2025.findings-naacl.306/) | Studies when to clarify across QA, translation and NLI; IntentSim uses intent uncertainty. Generic entropy/cost-based clarification is established work. |
| [Tsvilodub et al., Act or Clarify?, 2026 v3](https://arxiv.org/abs/2602.02843v3) | Models uncertainty/action-cost tradeoffs with expected regret and tests human decisions. The temporal-overlap/noisy-channel application here is narrower and supplies no transferred human-benefit result. |
| [Zou et al., 2020 author preprint](https://arxiv.org/abs/2008.00279) | Product-search clarification encounters uncertain and contradictory replies. Its response rates cannot calibrate video users or the parameters below. |
| [Sekulić et al., ECIR 2024](https://krisztianbalog.com/files/ecir2024-castmi.pdf) | Deciding whether to incorporate clarifications/answers matters for conversational retrieval; blindly incorporating feedback can hurt. |
| [Dong et al., NeurIPS 2024](https://papers.nips.cc/paper_files/paper/2024/hash/4b96695d9885f038110b8b16ef50e882-Abstract-Conference.html) | Considers temporal grounding with query–video non-relevance. Its relevance decision is model-produced, not a user's earlier/later correction. Missing retrieved support does not establish video-level absence. |
| [Mishra et al., FuzzySeek, IUI 2026](https://doi.org/10.1145/3742413.3789095) | Multimodal video-query refinement is established prior work. The current direction does not claim interaction itself is novel. Publisher full-text access was restricted during one lookup; no human-study result is transferred here. |

These sources motivate the question; they do not establish novelty, superiority or a realistic video reply-noise distribution.

## Mathematical contract

The method receives only a duration, the first candidate as the fixed shown interval, at most ten ordered candidate intervals with nonnegative weights, informative-channel mixture weight rho, independent unsure probability u, and question cost c. No target, label, reference, query/source/clip ID or future observed response enters planning. Candidate windows are predicted hypotheses, not annotation targets. Weights normalize into a hypothetical distribution p; they are not calibrated intent probabilities. Candidate order breaks exact action ties.

Actions and hypotheses use the same fixed intervals. Define `U(a,t) = 1[IoU(a,t) >= 0.5]` and `V0 = max_a sum_t p_t U(a,t)`. The same action set and utility apply after the reply. Otherwise, a no-question consensus/reranking gain could be falsely credited to clarification.

For earlier/later/overlap, `L(r|t) = (1-u) * (rho * 1[r=relation(t,shown)] + (1-rho)/3)`. For unsure, `L(unsure|t)=u`. **rho is informativeness, not response accuracy:** conditional categorical accuracy is `(1+2rho)/3`. All parameters are assumptions, with no human calibration claim.

The exact enumerated post-question value is `V1 = sum_r max_a sum_t p_t L(r|t) U(a,t)`. Ask only if `V1-V0-c > 0`, with a documented 1e-12 floating-point tie tolerance; ties skip. This prices unsure replies instead of merely bypassing them after asking. For two equal disjoint hypotheses in different categories, information value is `(1-u)*rho/2`; for u<1 the strict break-even condition is `rho > 2c/(1-u)`. At u=1 there is no information value.

For every observed reply, first compute evidence `e_r=sum_t p_t L(r|t)`. If zero, return `model_mismatch` with no posterior or selected action. This includes unsure when u=0, categorical replies when u=1, and unsupported categories under a perfect channel. Positive-probability unsure preserves the prior. A mismatch flags disagreement with assumptions, not a diagnosis of why the reply occurred or proof that the event is absent.

An identity-utility information value is diagnostic only. For shown/top interval [5,6] with weight0.4, earlier [0,5] with0.3 and overlap [0,6] with0.3, temporal baseline value is0.6 and perfect-reply value0.7. Identity information gain is0.3, versus temporal gain0.1. At cost0.2 a temporal planner skips even though an identity-based trigger asks.

## Immediate implementation and evaluation boundary

The pure [decision module](../src/clarify_video/question_value.py), [JSON CLI](../scripts/explain_question_value.py) and [process tests](../tests/e2e_question_value.py) use only the Python standard library and unchanged temporal metric/relation functions. The [synthetic simulator](../scripts/simulate_question_value.py) has no real-data input option. It stores method inputs separately from hypothetical truth and compares fixed triggers using one common question and temporal post-reply decoder. Refusals earn zero hit utility in these examples and still pay the question cost.

Analytical fixtures, exact rational reply enumeration, overlapping hypotheses, redundant actions, duplicate-weight splitting, exact interval boundaries, zero information/evidence, invalid values, injected privileged fields and immutable output behavior must pass before calling the core ready. JSON/log/CSV artifacts make verification repeatable. These checks establish implementation behavior, not empirical retrieval improvement.

A later descriptive audit may use only the already-fixed **70 fitting sources/140 episodes**, after a separate prospective source/input/protocol freeze and finite execution budget. It must retain both intents, source order, failures and the original400-source accounting. It cannot access the closed24-source assessment,38development or120confirmation cohort, redraw/expand the pool, fit a new model or retrospectively select a winning threshold. Observed historical replies must not enter the ask planner; only a separate annotation-based simulator can construct hypothetical replies for scoring. All comparisons must share the same question and post-reply decoder. Existing crop artifacts do not cover every counterfactual reply, so a top-ten-only audit cannot claim an equal-information win over the strongest crop control.

Any such audit is reused-TRAIN evidence under simulated responses, not held-out validation or human benefit. No empirical execution is activated by this document. The current paper/slides/source ZIP remain a preserved submission candidate while this new question is developed.
