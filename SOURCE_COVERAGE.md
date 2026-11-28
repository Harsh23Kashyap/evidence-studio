# Source coverage and scope ledger

Status: implementation before the prospective source-study freeze. No HaluEval model forward, source-case score, fitted benchmark policy, threshold selection or research result has been produced. The separate authored adapter fixtures below have run.

## Central paper

[R-Tuning: Instructing Large Language Models to Say ‘I Don’t Know’](https://aclanthology.org/2024.naacl-long.394/), NAACL 2024, Hanning Zhang and colleagues, including Heng Ji. The authoritative ACL PDF has 27 pages (7113–7139), 1,301 extracted layout lines, 8,513,019 bytes and SHA256 `80a77ff2da0e96e02e4f2ae860e45de16ef28fc3709db3d817c406b1bcff6119`.

All extracted text was read through EOF, including appendices, tables and references. All 13 figures were visually inspected on rendered PDF pages 1,3,5,6,16,21–27. Figure curves were reviewed qualitatively, not digitized or reconstructed as new results. The PDF/text/renderings stay in the ignored paper cache.

The paper identifies uncertain training examples from model errors, appends certainty language during instruction tuning, and combines answer confidence with certainty at inference. The proposed project transfers that inference idea to saved candidate answers; it will not reproduce the original training, trained weights or paper tables. The published experiments used 3B/7B/13B models and A100-40GB hardware. None of those training runs has been attempted here.

## Official R-Tuning release

Repository: https://github.com/shizhediao/R-Tuning . Pinned commit: `27e0384a0142b0f4e09bcdef9b216f432923fd4c`. The complete recursive tree is untruncated: 19 blobs, 915,398 bytes. The README and all 13 Python files were acquired from that commit and matched their Git blob hashes (14 files, 61,930 bytes). Every one was read through EOF:

| Path | Lines | SHA256 | Coverage |
| --- | ---: | --- | --- |
| `README.md` | 129 | `5e62e9ed0bdf8506b6816ceb2c9cd3abad681b57ff2f2d2ccdb7459b152871ed` | Read through EOF; not executed |
| `evaluation/FEVER/evaluate.py` | 116 | `316b0931767c5c4ac475528b1bfcc9b061c7017192db568b009480762c2bdae4` | Read through EOF; not executed |
| `evaluation/HaluEvalQA/evaluate.py` | 106 | `ab485eaa74729e48191b23636296f29eb6da4e5794166ec2869b8b8214031f91` | Read through EOF; not executed |
| `evaluation/HotpotQA/evaluate.py` | 110 | `e49d2de75e7ff0f3a24c384fb3c5467489ded90e62fdfd03255f440a8e4606fa` | Read through EOF; not executed |
| `evaluation/MMLU/evaluate.py` | 148 | `d8f6071df632d47328b51e0f48836bc9183d32129b1100b315d063f007624959` | Read through EOF; not executed |
| `evaluation/MMLU/results/calculate_ap.py` | 24 | `ab6ffdbf1003953b337bcc290e4a3be70a6eab60796a05273e2505687fc8d269` | Read through EOF; not executed |
| `evaluation/WiCE/evaluate.py` | 117 | `fac51017d42f7444a2432fc5714e493dea1309a93da989b93e916e4a8ccd540b` | Read through EOF; not executed |
| `evaluation/pararel/evaluate.py` | 104 | `e201631878070ec6d9e1f4ce562240badc48b8f6f2b7a526519478415bd23c9e` | Read through EOF; not executed |
| `evaluation/pararel/results/calculate_ap.py` | 24 | `ab6ffdbf1003953b337bcc290e4a3be70a6eab60796a05273e2505687fc8d269` | Read through EOF; not executed |
| `training/FEVER/run_fever.py` | 165 | `7d84268ff1d5afe5e523e91727e24366da06dec30855c507c95681e68c1ad133` | Read through EOF; not executed |
| `training/HotpotQA/run_hotpotqa.py` | 143 | `902b1f0660f1ea16253c46a0b70e1aedcc2ebcec091ace5bff1b6e6734ef0cd9` | Read through EOF; not executed |
| `training/MMLU/run_MMLU.py` | 194 | `96a7c641eb77da748fcd6fff628af1900a957c8dae57381b3e81db0129709d64` | Read through EOF; not executed |
| `training/WiCE/run_wice.py` | 164 | `7d04455cc0e578cedf5bc0a0e7bd5e5b2d6fcb4cff9ea8fe9855f1b839661874` | Read through EOF; not executed |
| `training/pararel/run_pararel.py` | 132 | `934a2606613658f54a1f4cb209c324f4f4b70ff8bce2c70ecc6040837d6be90b` | Read through EOF; not executed |

The five other blobs are three figures and two .DS_Store files. They were inventoried, not downloaded or treated as executable source. The repository tree contains no license file, trained weights or prediction JSON. GitHub's license field is null. The README links a dataset folder and an older clone URL; `hanningzhang/R-Tuning-code` returned 404 during this intake. This is evidence about the checked release, not proof that no checkpoint exists anywhere.

No unlicensed upstream R-Tuning code is executed, copied into owned implementation or proposed for redistribution. Independent implementation will follow the paper's mathematical scoring idea and documented task contract. Private raw source copies remain ignored.

Static source contract observations to keep separate from any published paper claim:

- FEVER evaluation returns dotted labels such as `SUPPORTS.` but indexes a map whose keys omit the dot.
- The MMLU evaluator checks `instance[1]` against the predicted letter, while its formatter and training code put the label in the final list field (`sample[5]` for four choices).
- ParaRel's uncertainty-construction accumulator is recreated inside the per-example loop. FEVER/WiCE sampled branches later refer to `probs` created only in the other branch.
- The generative score paths can divide by a zero token count if the stop token comes first; training's first-period slicing also has a distinct no-period case.

These observations come from reading the pinned files. They do not establish which unpublished code/checkpoint generated the paper's reported numbers. Any new driver will use a common validated adapter for every study arm, with legacy-contract observations separated from the extension comparison.

## Actual candidate dataset

[HaluEval official release](https://github.com/RUCAIBox/HaluEval), commit `b7253db3cdaa0ab2c382f92b26b390109174f77e`, is the proposed source of saved question/evidence/candidate-answer pairs. Its `data/qa_data.json` is 6,164,420 bytes and 10,000 JSONL rows; the exact Git blob `981d8944c2a74937a9556d50dd12ffb493d95c27` was verified. Each row has `knowledge`, `question`, `right_answer` and `hallucinated_answer`.

README, MIT license (copyright 2020 RUCAIBox) and the QA judging instruction were acquired and read through EOF. The README says QA knowledge/questions/right answers come from HotpotQA/Wikipedia; hallucinated counterparts were generated and filtered with ChatGPT. They are publisher-provided benchmark labels, not 10,000 newly human-verified factuality judgments. The general-user subset has a different annotation procedure and is not part of this proposed study.

The first prescore lexical eligibility pass found 1,027 paired rows after symmetric nonempty/distinct-answer checks, requiring both answers to contain 3–40 whitespace words and a minimum/maximum word-count ratio of at least 0.5. Exclusions: 6,981 outside the word-count bound; 1,992 outside the ratio; 0 empty; 0 identical. This selection was chosen before model scores to reduce the obvious short-correct/long-hallucinated style confound. A tokenizer/context/duplicate-question ledger and exact selected IDs must be frozen before any model call. These counts are source metadata, not model results.

Raw benchmark text, upstream caches and any saved source model outputs remain private. Public delivery is limited to owned code, acquisition URLs/hashes, numeric aggregates, anonymous hash witnesses and original application examples, with appropriate notices. The repository's MIT notice is preserved without asserting that it replaces all underlying HotpotQA/Wikipedia terms.

## Native artifacts inspected without inference

- `Qwen/Qwen2.5-0.5B-Instruct` revision `7ae557604adf67be50417f59c2c2f167def9a775`: current public, ungated, Apache 2.0. Model card and full Apache notice read. Cached safetensors exists (988,097,824 bytes); no download or model load has been performed for this project. This is an instruction-tuned Qwen model, not an R-Tuning-trained checkpoint.
- `lytang/MiniCheck-Flan-T5-Large` revision `96eafd01cee2d16cf81aaa2fb226b14f422a37b3`: current public, ungated, MIT in model-card metadata. Full model card read; its `/LICENSE` path returned 404, so no separate model-file notice is invented. The existing Greg project has its recognized-source 3,132,786,242-byte checkpoint and verified SHA256 `41291881e13c6235ed47149cec903bee9493e45d9d7325587a9fa2e266c526c0`; reuse will require a fresh byte/hash check and root's compute clearance. No MiniCheck inference was run here.
- `openlm-research/open_llama_3b` revision `141067009124b9c0aea62c76b3eb952174864057`: public, ungated, Apache 2.0 metadata verified as the original-paper base-model lead. Its weights were not downloaded; the smaller cached model is the proposed bounded transfer scope.

A static tokenizer-format check with cached Qwen tokenizer JSON (tokenizers 0.23.2) confirms ` sure` is one token 2704 and ` unsure` is one token 42903. Bare `unsure` uses two tokens. The planned probe therefore ends with a documented `I am` prefill and scores those space-prefixed completions, with no first-token substitution or silent truncation. This is tokenizer inspection, not a model prediction. The full cached chat template was read; tools/remote code are not used.

## Other leads, not claimed read fully

Only abstracts/metadata were inspected for arXiv 2502.16143 (The Law of Knowledge Overshadowing), 2407.08039 (Knowledge Overshadowing Causes Amalgamated Hallucination), and 2502.17832 (MM-PoisonRAG, current v4). None is part of the proposed scored baseline, and no full reading or reproduction is claimed for them. The six R-Tuning Drive subfolders were inventoried through public metadata only; their datasets were not bulk-downloaded. No trained predictions or weights appear in those observed listings.

## Dedicated reference implementation coverage

The existing MiniCheck source snapshot was checked against every relevant official Git blob at commit `b58b9fa69acbd1015ec970fa65dd752413a053d2`: README, Apache 2.0 license, package metadata, `minicheck/minicheck.py` (156 lines) and `minicheck/inference.py` (506 lines). All five were read through EOF. This is distinct from the model card's MIT declaration. No upstream optional vLLM, paid API, remote-code or SentenceFusion branch will be executed. The owned native adapter uses the documented singleton Flan-T5 leaf computation, fixed QA wrapper and a single bounded document. The MiniCheck paper itself is not claimed fully read in this lane.


## Authored native preflight

The two fictional copper/silver candidates completed the prospectively specified production and independent paths: 16 Qwen and 4 MiniCheck model-forward calls, zero HaluEval forwards. Exact request/token identities and six-decimal scores matched; maximum Qwen logit/log-probability difference was 3.55e-15 and MiniCheck difference was zero. These validate adapter arithmetic/provenance, not benchmark accuracy or prompt quality. Receipts and code hashes are in `sources/authored-fixture-validation.json`; the original attempt ledger remains private.

The pinned framework warned that the MiniCheck shared embedding and output-head checkpoint values differ, and preserved them untied. The checkpoint/config were not edited to silence that warning. This local execution is pinned to the stated framework and artifact; equivalence to every historical training/inference framework is not claimed.
