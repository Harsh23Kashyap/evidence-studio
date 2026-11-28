# Evidence-conditioned confidence on saved answers

The proposed evidence calibrator did **not** improve the frozen primary metric. It ranked the publisher-right candidate above its hallucinated counterpart on 157 of 160 test questions (98.125%), exactly matching the internal-knowledge and neutral-wording calibrators. Its gain over the strongest of all twelve controls was 0 percentage points, with a conditional paired-bootstrap interval of [0, 0]. The prespecified target, at least 5 points with a positive lower endpoint, was missed.

This is a saved-candidate inference study inspired by [R-Tuning](https://aclanthology.org/2024.naacl-long.394/). Qwen2.5-0.5B-Instruct did not generate the candidate answers and was not fine-tuned. The checked R-Tuning release did not contain the trained checkpoints or prediction files needed for a full paper reproduction. This result concerns the independent transfer described in the frozen protocol.

## The measured comparison

All three calibrators use the same six-feature ridge-logistic form and 80 development pairs. They differ only in the certainty signal: internal knowledge, evidence support or neutral factuality wording. Features also include complete supplied-answer likelihood, answer length, two lexical overlaps and source length. The test has 160 question groups and two supplied candidates per group. A win scores one, a tied final score half, and a loss zero.

| Method | Original-source wins | Ties | Pair-ranking score | Source-withheld score |
|---|---:|---:|---:|---:|
| Evidence calibrator L_CE | 157 | 0 | 98.125% | 77.1875% |
| Internal calibrator L_CS | 157 | 0 | 98.125% | 78.7500% |
| Neutral calibrator L_CN | 157 | 0 | 98.125% | 79.6875% |
| Source word overlap | 135 | 25 | 92.1875% | 49.6875% |
| Shorter answer | 126 | 17 | 84.0625% | 84.0625% |
| MiniCheck support | 127 | 0 | 79.3750% | 39.3750% |
| Supplied-answer likelihood C | 123 | 0 | 76.8750% | 28.7500% |
| Likelihood/evidence mean CE | 123 | 0 | 76.8750% | 31.8750% |
| Likelihood/internal mean CS | 122 | 0 | 76.2500% | 26.8750% |
| Likelihood/neutral mean CN | 115 | 0 | 71.8750% | 26.8750% |
| Raw evidence certainty E | 103 | 0 | 64.3750% | 36.8750% |
| Raw internal certainty S | 78 | 0 | 48.7500% | 31.2500% |
| Raw neutral certainty N | 68 | 0 | 42.5000% | 25.6250% |

The three fitted methods have identical per-question primary outcomes on this sample. That makes their observed paired-bootstrap differences degenerate at zero; it does not establish their equivalence on new questions, models or distributions. Every draw re-selected the maximum from all twelve controls, including raw E and simple CE. Neither a weaker comparator nor a small secondary AUROC difference substitutes for the primary test.

High pair-ranking scores need caution here. Both answers were supplied, classes are balanced, the subset has short length-matched answers, and lexical overlap is a strong control. The fitted methods share those features. This experiment does not isolate a causal benefit from any one lexical feature, and 98.125% is not open-ended QA accuracy. A useful follow-up would hold lexical/style cues more tightly matched and test on independently annotated alternatives.

## Withholding a source changes the tradeoff

Labels remain the publisher's right/hallucinated labels in both views. Removing the source is an evidence-sensitivity ablation; it does not make a correct world-knowledge answer newly false or create fresh entailment labels.

The evidence calibrator's empirical cutoff, selected only on development candidates, is 0.152153. On the 320 original-source test candidates it accepts 195, including 36 publisher-hallucinated candidates: 18.4615% accepted-candidate error. It withholds one of the 160 publisher-right candidates.

Apply that same cutoff with the source withheld and it accepts zero candidates. Accepted-candidate error is **undefined**; all 160 publisher-right candidates are also withheld. This is a cutoff filter over saved scores, not a claim that the language model learned to refuse generating answers.

Raw evidence certainty itself has no qualifying development cutoff under the frozen requirements of empirical error at most 20% and at least 30 accepted candidates. Internal and neutral raw certainty also use the abstain-all sentinel. The site preserves those states and offers an explicitly descriptive cutoff replay. It does not certify a safe threshold.

Native MiniCheck's 79.375% original-source pair score uses a fixed declarative QA wrapper, while its released input contract is sentence-level document/claim support. This transfer result is not a reproduction or refutation of its official benchmark scores.

## Scope, execution and validation

The original HaluEval QA release has 10,000 rows. Symmetric eligibility leaves 1,027; hash order selects 80 development and 160 test groups before model scoring. Both candidates and views stay together. The publisher generated/filtered the hallucinated side with ChatGPT; these are not 10,000 newly human-verified labels. Pretraining overlap and entity overlap are not ruled out.

The run completed all 4,800 source forwards, followed by the fixed 32-Qwen/8-MiniCheck independent native recheck. Three fictional pre-score adapter passes add 48 Qwen and 12 MiniCheck calls. Total recorded forwards are 3,920 Qwen and 980 MiniCheck, including those checks. All required native comparisons passed, all three development fits converged, and the independent scalar recount passed. No failed result was replaced, no source run was repeated, and no scientific target or code changed after scoring.

The 408.976-second source-to-report runtime is a single shared-machine observation. Per-receipt elapsed times include forward evaluation, CPU normalization and synchronization; measurements are shared by several policies. No equal-runtime or deployment-efficiency gain is inferred. The macOS process peak RSS was 3,605,954,560 bytes; it is not a complete GPU-memory measurement.

The scientific commits preceded inference. The final coordinating current-hash receipt followed launch; the exact chronology and its limitation are explicit in [EXECUTION.md](EXECUTION.md). Full local validation is stronger than clean public CI, which lacks the excluded source text, full token requests and cached model artifacts. See [VALIDATION.md](VALIDATION.md).
