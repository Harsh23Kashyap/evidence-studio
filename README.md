# Evidence Studio

[Interactive review](https://harsh23kashyap.github.io/evidence-studio/upgraded/)

[Open the interactive workbench](https://harsh23kashyap.github.io/evidence-studio/)

A saved-answer confidence study and interactive evidence workbench inspired by [R-Tuning](https://aclanthology.org/2024.naacl-long.394/). The evidence-conditioned calibrator ranked 157 of 160 test pairs correctly, exactly tying the strongest controls. It missed the frozen five-point improvement target.

The extension tests a fixed evidence-conditioned certainty query against internal and neutral wording, supplied-answer likelihood, simple mixtures, lexical/style controls and native MiniCheck. Both source-present and source-withheld measurements were acquired separately. All twelve controls remain in the primary maximum. Qwen2.5-0.5B-Instruct did not generate the candidate answers, and no LLM was fine-tuned.

The checked R-Tuning release did not supply the checkpoints/predictions required for a full paper reproduction. This repository implements the bounded inference transfer in [PROTOCOL.md](PROTOCOL.md), with actual HaluEval publisher pairs, an independent validator and a frozen negative result. The raw benchmark text and full token requests stay local; public files contain numerical scores, hashes, source metadata and owned examples.

- [Findings](FINDINGS.md) explains the primary tie, strong lexical cues and source-withheld false refusals.
- [Validation](VALIDATION.md) separates full local source/native checks from the clean public scalar recount.
- [Execution](EXECUTION.md) records the prospective commits and the coordination-gate timing limitation.
- [Source coverage](SOURCE_COVERAGE.md) records the primary paper and inspected releases.

The site compares actual saved measurements, exposes the full method ranking and cutoff tradeoff, and includes a fictional support-workflow exercise with explicit evidence-pointer rules. Browser replay makes no model call and does not certify safe deployment.

## Local use

Use Python 3.11.14 and the pinned requirements for the full local environment. Models, publisher text and full requests are excluded. The native runner requires the original prospective Git history, exact private inputs/artifacts and a committed freeze; it refuses existing outputs. It is not an automatically resumable public benchmark command.


For the commands below, first use the isolated research checkout described in the [reproduction guide](presentation/REPRODUCING.md). This branch also contains maintained website and publishing changes.

```bash
python -m unittest discover -s tests -v
python src/validate_results.py --public
node --test tests/test_app.mjs
python scripts/build_site.py
python -m http.server 8817 --directory website
```

The full local checker is `python src/validate_results.py` with all original private artifacts present. It rebuilds the source selection and token requests, checks raw receipt arithmetic, model hashes and the fixed independent native comparisons. It does not make more model forwards. `requirements.lock` records the local environment; a public numeric recount needs NumPy, while the complete authored suite also inspects the named dependency metadata.

Own code is MIT; third-party artifacts keep their licenses and exclusions in [THIRD_PARTY.md](THIRD_PARTY.md). No affiliation, professor endorsement, opening or application submission is implied.

The four standalone SVG/PNG figures in `website/figures/` were rendered from the existing validated observations by `scripts/make_figures.py`, using a separate existing Matplotlib 3.11.2 environment. Plotting did not change the frozen inference environment or refit a model.

Standalone figures: [paired rankings](website/figures/paired-ranking.svg), [source sensitivity](website/figures/source-sensitivity.svg), [risk/coverage](website/figures/risk-coverage.svg), and [descriptive calibration](website/figures/descriptive-calibration.svg). PNG versions are beside each SVG.

[Website quality record](QUALITY.md): native interaction and keyboard checks, full-document axe scopes and preserved limitations. Final official PageSpeed measured mobile 98/100/100/100 and desktop 100/100/100/100, with displayed CLS 0 and 0.004 respectively. These are individual lab observations; both earlier reports and the mobile Speed Index increase after the first-render fix are retained. A final actual-function regression and native HTTP-failure sequence verify that early comparison requests recover after a failed summary download. No spoken screen-reader certification is claimed.
