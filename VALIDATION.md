# Validation

The strict local and public scalar validators both passed on the unchanged saved study. Neither validator makes additional model forwards.

| Layer | Evidence and result |
|---|---|
| Prospective freeze | Input commit `9773c1ae4d1258b573564fa687368bf251870bd3`; manifest commit `282d87a4408981704f1c56d89cf5d25eba727bf9`; SHA256 `bf7ae1f2f04fca41668d68716fd55b62c08be1d25f83db63ebf312700a3cf8ed`; all 40 public paths and 3 private inputs match |
| Source and selection | Independent rebuild of all 10,000 publisher records, all exclusions, 1,027 eligible groups, exact ranked 240-group selection, 80/160 split and publisher labels passed |
| Token requests | Separate literal formatter independently rebuilt all 4,800 full requests, prefix boundaries, target spans and public/private manifests |
| Runtime artifacts | Fourteen weight/config/tokenizer files freshly byte/hash checked |
| Required inference | Complete unique 4,800-source-receipt set; no missing, failed or nonfinite source measurements |
| Native recheck | Prespecified first two canonical candidate IDs in each split; both views/all probes; 32 Qwen plus 8 MiniCheck forwards passed exact identities, fixed tolerances and six-decimal comparisons |
| Fitting | Three declared six-feature fits converged; independent development means/scales, objective and scalar stationarity residuals passed; test data never enters the fitter |
| Outcomes | 960 candidate/view rows, all 13 methods, every threshold, tied ranking numerator, AUROC/AP, descriptive bin and source-change value recounted |
| Uncertainty | All 2,000 PCG64 bootstrap index draws and differences regenerated; the maximum of all 12 comparators is re-selected in every draw |
| Authored tests | 26 pre-score Python tests passed, including numerical, label-noninterference, corrupted arithmetic/provenance/cardinality, bootstrap truncation, constant-feature, stronger-control ceiling and Git-freeze fixtures |
| Application arithmetic | Seven Node tests cover every shipped method/view ranking and development-cutoff result against the independently validated Python evidence, the exercise truth table, initial five-row static preview, zero-acceptance/tied-score boundaries, and an actual-function async retry regression |

The independent audit modules import no production scoring, fitting or selection functions. The static input audit uses the separate native-recheck formatter, not the production prompt builder. The raw native checker independently recomputes normalization arithmetic and compares the saved independent model receipts. It is not a new proof of semantic correctness for each publisher label.

Before freeze, the full numeric fixture caught an exactly constant nonzero column acquiring a tiny spurious standard deviation. Both the production and independent implementations now explicitly recognize constant columns, as the protocol requires. Another fixture makes E/CE stronger than the original ten comparators, so their omission from the primary ceiling cannot pass. These corrections occurred before source scoring; the native adapter proof was not changed by them.

Three fixed fictional adapter passes are retained, including the import-cleanup pass. The final proof records the exact six current adapter/script hashes. Costs include all three passes, not only the last successful one.

The original `results/study.json` SHA256 is `ed499ec87071608609a0aee4430707d92661b98b63201ce08084834d4df7d58a`. Public `results/validation-public.json` recounts numeric evidence, costs and hash identities. `results/validation-local.json` additionally records the source, full requests, model artifacts and saved native rechecks checked locally. A clean public clone cannot claim that stronger local check without separately acquiring the excluded artifacts.

The final coordinator current-hash/absence receipt completed after launch and observed outputs. It is not a prelaunch absence verification. The input/manifest commits, local prelaunch absence proof and adapter proof still preceded inference. The run continued unchanged with explicit authorization; no stop/restart or retrospective scientific edit followed. Per-request exact UTC timestamps were not recorded, so the first forward's precise wall-clock time is unavailable. See [EXECUTION.md](EXECUTION.md).

Browser screenshots, accessibility, interaction and performance testing have their own delivery record. Passing these scientific checks is not a browser-quality claim.
