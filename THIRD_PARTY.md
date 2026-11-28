# Sources and rights

The MIT license covers this project's independently written code and owned examples. It does not relicense model weights, upstream code, paper text, source datasets or fonts.

| Artifact | Source, pin and public boundary |
|---|---|
| R-Tuning paper | [NAACL 2024 paper](https://aclanthology.org/2024.naacl-long.394/), full text/figures read locally; paper bytes and extracted text are excluded |
| R-Tuning repository | [shizhediao/R-Tuning](https://github.com/shizhediao/R-Tuning), commit `27e0384a0142b0f4e09bcdef9b216f432923fd4c`; no license file was present in the checked tree. No upstream source code is executed or redistributed |
| HaluEval QA | [RUCAIBox/HaluEval](https://github.com/RUCAIBox/HaluEval), commit `b7253db3cdaa0ab2c382f92b26b390109174f77e`, QA Git blob `981d8944c2a74937a9556d50dd12ffb493d95c27`; publisher MIT. Underlying HotpotQA/Wikipedia text and generated answers have separate provenance. All raw question/evidence/answer text remains excluded; numerical observations and hash-only identities are exported |
| Qwen model | [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct), revision `7ae557604adf67be50417f59c2c2f167def9a775`, Apache 2.0. Weights/config/tokenizers are cached locally, not redistributed |
| MiniCheck model | [MiniCheck-Flan-T5-Large](https://huggingface.co/lytang/MiniCheck-Flan-T5-Large), revision `96eafd01cee2d16cf81aaa2fb226b14f422a37b3`; model card declares MIT, while a separate checkpoint `/LICENSE` was unavailable. No checkpoint files are redistributed |
| MiniCheck reference code | [Liyan06/MiniCheck](https://github.com/Liyan06/MiniCheck), commit `b58b9fa69acbd1015ec970fa65dd752413a053d2`, Apache 2.0. The input/decoder contract was inspected; the new adapter is independently written. Optional remote-code/API/vLLM/SentenceFusion branches were not used |
| Instrument Sans | Rodrigo Fuenzalida/Jordan Egstad and the Instrument Sans Project Authors, SIL OFL 1.1. Only the normal Latin variable WOFF2 is served. Full OFL and acquisition metadata are beside the file |
| Public Sans | USWDS/Dan Williams/Pablo Impallari/Rodrigo Fuenzalida and the Public Sans Project Authors, SIL OFL 1.1. Only the normal Latin variable WOFF2 is served; OFL/acquisition metadata are retained |
| Design process | UI app critique and [Unslop by Damir Sokolovsky](https://github.com/heydamir/unslop), pinned `620163eedb3529d9cd23a3994ed8d287d06f760d`, CC BY 4.0. Used as design guidance, with no upstream screenshots or example product assets copied |
| UI Skills | `ui-skills@0.2.4` routing plus fixing-accessibility/fixing-motion-performance guidance. CLI documentation was read; no library runtime or source assets are bundled |
| axe-core | A local development-only QA copy; ignored from Git and excluded from Pages/public publication |

Runtime packages remain under their own licenses. The model manifests contain URLs, byte counts and hashes rather than the excluded artifacts. Numeric token IDs can reconstruct benchmark text, so the complete request files remain private even though the public request manifest has hashes and lengths.

The MiniCheck checkpoint has different stored shared/lm-head values. The pinned Transformers loader retains them untied and emits a warning. The original configuration and warning were preserved; no config alteration was used to silence it. Framework/version differences remain part of the execution boundary.
