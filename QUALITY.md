# Website quality record

The final measured runtime is `0a0d2dcebbc4807eddd42e663a07cbc487e82abc`, which passed CI/Pages run 46166395519. All 23 hosted runtime files returned HTTP 200 and matched that Git commit at 2026-11-28 16:43:16.704258 UTC. A later documentation-only revision keeps those runtime bytes unchanged.

The application uses saved study SHA256 `ed499ec87071608609a0aee4430707d92661b98b63201ce08084834d4df7d58a`. Seven Node checks cover shipped method/view rankings and development cutoffs against independently validated Python evidence, tied/empty cutoff boundaries, the authored exercise, all ten first-pair native values in initial HTML, and the actual case-loader function’s early-summary retry branch. Static shipping and plain-object VM checks are not browser tests.

## Accessibility and native interaction

The coordinating agent used its supported native browser binding. This implementing agent's CUA binding exposed no browsers; no headless/CDP fallback was used. The private development harness constructs explicit expanded/error/editor states through normal DOM handlers; those fixtures are distinct from native clicks and keyboard observations.

| Full-document axe state | Violations | Passed checks | Incomplete checks |
|---|---:|---:|---:|
| 1440 px app frame, default | 0 | 47 | 0 |
| 768 px app frame, 200% text | 0 | 47 | 0 |
| 390 px app frame, 250% text, expanded notes | 0 | 52 | 0 |
| 390 px app frame, 250% text, page editor | 0 | 51 | 1 |
| Source editor | 0 | 20 | 1 |
| 390 px/250% missing-source exercise | 0 | 46 | 0 |

The expanded 390 px app document also measured 390 px at 45 px body text; the 768 px document measured 768 px at 36 px body text. These are browser app-frame measurements, not a physical-device claim. The editor incompletes concern tiny SVG list digits and overlapping source/gutter text. A complete manual contrast review of those nodes remains unperformed.

Native observations covered:

- All 13 method radios, both evidence views, case reveal/next, no-match search/clear and 20-to-40 load-more.
- All seven manual replay stages with filtered pair 005 / hash `0327f33892` preserved. Play→Pause, Reset and automatic completion were also observed. Manual source-withheld stage-zero wording matches its view.
- Cutoff keyboard Home: 320/320 accepted, 50% error. End: 0/320, error undefined, 160 right candidates withheld. Restore: 195 accepted, 36 wrong and one right candidate withheld.
- Actual JSON download/readback: seven setting fields, including the measured-data identity, selected view/method/case/cutoff and filters.
- Authored conflicting-silver release prevented, supported-copper release allowed and missing-source hold. No external release occurs.
- Source Styles read, unchanged Apply, Back/Cancel and Shift+Tab to Back; dialog closed, own stylesheet preserved, contentEditable false and focus restored to the edit button.
- An authored summary 503 retains the actual static pair 001 preview (C 0.737/0.089); Retry restores the 160-pair queue. Error injection belongs to the private harness, not an observed production outage. Earlier case-file retry was observed; its initial error AX snapshot was not separately retained. A final actual HTTP fixture returned summary 503 once: native Compare while unavailable → Retry download → Compare loaded all 160 pairs without a reload. This compound path was checked separately from the simpler summary retry.

Failed reports remain private. Initial fixes included selected-caption contrast (4.26:1 before darkening), prohibited span/div accessibility labels, and meaningful source text fading when excluded. The source now stays legible with an explicit excluded label, and the exercise verdict mark follows its rule. Desktop native values were moved away from the floating utility corner. Replay now pins its starting pair across outcome re-filtering.

No spoken VoiceOver/assistive-speech session, physical-device session, native OS reduced-motion setting, clipboard roundtrip, print/PDF output or exhaustive rich-text menu audit was performed. Reduced-motion and print rules are implemented; their presence is not a native pass. Axe is an automated audit, not screen-reader certification.

## Official performance measurements

All three observations used official PageSpeed Insights UI/Lighthouse 13.6 with no CrUX field data. Scores are performance/accessibility/best practices/SEO. Displayed metrics are preserved rather than rounded into a stronger claim.

| Runtime / observation | Device | Scores | FCP / LCP | TBT | Speed Index | CLS |
|---|---|---|---:|---:|---:|---:|
| fbe7eff, 28 Nov 2026 21:43:38 IST | Mobile | 99/100/100/100 | 960/960 ms | 0 ms | 2215 ms | 0.056 |
| fbe7eff, same report | Desktop | 94/100/100/100 | 276/276 ms | 0 ms | 525 ms | 0.146 |
| eebdd6a, 28 Nov 2026 21:56:29 IST | Mobile | 98/100/100/100 | 956/956 ms | 0 ms | 3947 ms | 0 |
| eebdd6a, same report | Desktop | 100/100/100/100 | 312/312 ms | 0 ms | 388 ms | 0 |
| 0a0d2dc, 28 Nov 2026 22:14:23 IST | Mobile | 98/100/100/100 | 951/951 ms | 0 ms | 3929 ms | 0 |
| 0a0d2dc, same report | Desktop | 100/100/100/100 | 270/270 ms | 0 ms | 436 ms | 0.004 |

[Initial official report](https://pagespeed.web.dev/analysis/https-harsh23kashyap-github-io-evidence-studio/42p949fvqpfq2rpzoulteb) and [targeted-fix official report](https://pagespeed.web.dev/analysis/https-harsh23kashyap-github-io-evidence-studio/ym3qa6h7fgx3sh1bbeuf77), and [final recovery-fix official report](https://pagespeed.web.dev/analysis/https-harsh23kashyap-github-io-evidence-studio/52e1hcw5pjj4n7a5ehbkft).

The initial insight attributed 0.145 CLS to the trace. Its initial HTML had an empty five-row list and a short loading finding. The corrected builder emits the actual validated first pair, all five native rows, case identity and finding in the first response; JavaScript replaces them with the same data/geometry. Both normal fonts are preloaded. No fabricated scores, new inference or scientific-result change was involved.

The targeted shift fix worked: measured CLS became 0 on both devices. Mobile Speed Index was higher and its performance score one point lower in this single rerun; not every metric improved. These are individual lab observations, not field-performance guarantees. There was no unchanged-code retry merely to obtain 100.

## Final recovery correction

An actual-function regression found that requesting cases before the summary existed could leave a resolved-null promise cached, preventing later retry. The failed regression is retained privately. The loader now returns before allocating that promise when the summary is unavailable. The seventh Node test executes the shipped function in a plain-object VM, and the coordinating agent verified the same HTTP 503 → early Compare → Retry path with native browser clicks. The final performance measurement follows this real JavaScript change; it is not an unchanged-code score retry. Its desktop UI displays CLS 0.004 even though the score calculator rounds it to zero. All scientific files, saved measurements and first-render geometry are unchanged.
