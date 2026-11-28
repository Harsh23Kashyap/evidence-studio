# Evidence Studio design contract

Written before frontend implementation and before benchmark outcomes. Outcome wording and plotted values will come from the validated run, including a negative or inconclusive primary result.

## Purpose and direction

A researcher compares a saved answer with its source present and withheld, then checks whether fitted confidence adds value beyond all twelve controls. The first screen should make that experiment understandable without opening the protocol.

The working direction is a light table: two aligned views of one candidate, with the evidence aperture either open or closed. Its signature is the same five measurement channels crossing that boundary. This is a measurement schematic, not a model-internals visualization. Keep the controls quiet and spend the visual detail on this comparison.

Three directions will be rendered at actual browser sizes before the final selection:

| Direction | Structure, type and color | Signature | Tradeoff |
|---|---|---|---|
| Light table | Asymmetric opening; aligned present/withheld panes; Instrument Sans and Public Sans; pale neutral surfaces, graphite text, muted wine accent | An evidence aperture changes while the candidate stays fixed | Best match to the paired intervention; labels must remain clear on a phone |
| Signal desk | Full-width five-channel strip; compact technical sans; pale graphite and slate blue | A row of measured confidence traces | Dense comparisons work well, but the opening can resemble another dashboard |
| Reading room | Large candidate index beside a ruled comparison sheet; humanist sans; white, charcoal and dark brown | A margin connecting a claim to its evidence view | Strong detail browsing, but risks the paper-like appearance the owner rejected |

Default to Light table unless native renders expose a concrete weakness. Borrow the compact five-channel strip from Signal desk. Do not blend the three palettes or copy a reference site's layout.

## Tokens

Use plain HTML, CSS and JavaScript, custom inline SVG and local licensed fonts. No UI runtime, paid library or model API is needed. Verify font licenses before copying files. Keep the corrected shared editing utility as separate infrastructure; its style lookup must target `#ui-page-styles`.

| Role | Decision |
|---|---|
| Surface | `#F6F6F7`; raised `#FFFFFF`; secondary `#ECEDEF` |
| Text | Primary `#292C31`; secondary `#555B64`; muted `#626872` |
| Accent | `#754B56`, only on primary action, selected view and proposed-method data |
| Lines and focus | Input border `#7A7F88`; quiet separators `#D5D7DB`; focus `#754B56` |
| Shapes | Controls 8px; comparison pane 16px; no repeated pill/card grids |
| Spacing | 4, 8, 12, 16, 24, 32, 48, 64px; mobile page inset 16px, desktop 32px |
| Type | Body 18/1.55, labels 16/1.4, supporting text 14/1.5, heading 32/1.15, display 56/1.05 desktop and 40/1.1 phone; weights 400, 500, 600 |

All type scales with the page's font-size control. Measure contrast before delivery; the hex choices are design decisions, not a claimed contrast pass. Charts use tabular figures and direct labels. Sentence case throughout; no tracked overlines, italic headline accents, gradients, glows or decorative stock nodes.

## Page and application

Opening: a short experimental question, one real paired figure, the actual primary finding and one action, “Compare the two views”. A second quiet link opens the method. The primary maximum includes E and CE; never compare only to an easy control in the headline.

Workbench: native radio groups for evidence view and method, a searchable case queue with complete variable-height rows, previous/next controls and a publisher-label reveal. Show hash-based case identity and numeric measurements; keep benchmark questions, passages and answers private. Use a dot plot for original/withheld confidence and a paired rank strip for the two candidates. The publisher's label stays unchanged when evidence is withheld.

Results: one ranked comparison chart, the primary gain/interval/target statement, risk versus coverage, the source-sensitivity distribution and a secondary calibration plot with its scope. Each figure has a table and explicit denominators. The “Shorter answer” comparator does not receive a probability-calibration plot. Zero accepted means error undefined. Long notes and cost/provenance details open on demand.

Application: an owned fictional support-review exercise uses explicit browser rules to decide whether an answer has a usable evidence pointer. The visitor can remove evidence, select a candidate, release or hold it, and reset. Label it “Authored exercise; no model call”. It illustrates an application of the measurement idea, without borrowing benchmark text or claiming a deployed safety guarantee.

## Motion and states

One finite comparison replay, approximately 4.4 seconds: candidate fixed, source present, measurements shown, source withheld, changed measurements shown. Provide Play, Pause, Next step and Reset; stop after the final step and when the document is hidden. Use opacity and transforms with a shared ease-out curve; 180ms control feedback and 300ms view changes. No autonomous loops, typewriter headings or fake inference progress. Reduced motion uses immediate state changes and manual steps.

Design loading, partial, empty search, zero accepted, unavailable figure and fetch-error states before polishing populated content. Error copy: “The saved measurements did not load. Retry the download.” Empty queue: “No cases match these filters”, with “Clear filters”. No destructive action persists remotely. Downloaded replay settings include measured-data identity, method, view and filters, without raw source text.

## Quality and delivery

Native CUA renders and interaction checks at 1440, 768 and 390px; phone 200% and 250% text with every disclosure open. Fit SVG labels within their actual viewBox at those sizes; keep code/tables in named keyboard-scrollable containers. Check every control, no-match state, retry branch and settings download/readback. Preserve the known utility fixes: wrapping edit actions/source header, nonzero SVG icons, explicit page-style ID, labelled editor, Shift+Tab escape to Back, and height-relative hidden skip link.

Run full-document axe in default, expanded, large-text, editing and source states; retain incomplete findings and separate DOM-driven fault fixtures from native interactions. Report spoken screen-reader, OS motion, clipboard and print gaps honestly. Inspect each saved screen against the UI/Unslop rubric before public delivery. Official mobile/desktop PageSpeed testing follows deployment; no guessed scores. Publish only after the source/byte allowlist review.

Built by Harsh Kashyap with Codex assistance will be visible in the footer. UI/Unslop process credit: Damir Sokolovsky, [Unslop](https://github.com/heydamir/unslop), CC BY 4.0; UI app critique incorporates its adapted rubric. No source screenshots, text or unlicensed code are copied into the product.
