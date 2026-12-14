# Daily development

Continue from the latest [run ledger](research/runs/), current source, recent commits and open PRs. Inspect repository instructions first. Keep each run focused on a useful implementation with reproducible validation and a short source-linked record. Preserve unfinished work and use a `codex/` branch. Do not repeat completed research unless new evidence affects the current priority.

The dedicated local checkout was recovered from the verified GitHub main commit on 21 November 2026. The original cloud-backed checkout was not modified. Keep experimental FCS files, workspaces, generated outputs and credentials out of commits.

## Completed

- Independent preprocessing acceptance rejects ambiguous case-insensitive Time parameters before any silent last-column selection, preserves rejected-import session/gate state and CLI outputs, and adds a portable byte/arithmetic reference. Full batch/browser checks and the unchanged failed public-count qualification are recorded in the [14 December independent review](research/runs/2026-12-14-preprocessing-independent-review.md).

- Reconciled pending preprocessing PR #29 with accepted histogram-batch main #30, retaining both feature sets, the accepted status of #27 and the current template queue. See the [14 December record](research/runs/2026-12-14-preprocessing-batch-integration.md). The running primary app remains preserved.

- Shared browser/native preprocessing validation rejects invalid applied gain, Time timestep and amplification metadata before constructing a sample, with keyword-specific diagnostics. Missing defaults, Time gain handling, legacy logarithmic offset behavior, measured non-finite DATA, event order and source hashes are preserved. Mixed-ZIP and independent synthetic arithmetic references pass; see the [13 December record](research/runs/2026-12-13-preprocessing-metadata.md).

- Reviewed per-sample histogram batches from a comparison: 1–12 numbered SVG/PNG figures, common visible axes and exact common edges, explicit source/group/count review, no partial export for incompatible samples, full-event/source-bound records and bounded sequential rendering. See the [guide](HISTOGRAM_BATCH.md), [13 December ledger](research/runs/2026-12-13-histogram-batch.md) and `examples/verify_histogram_batch.py`. Frozen captures and reusable analytical templates remain distinct.

- Reconciled the FCS inspection fix in PR #27 with accepted four-slot annotation main #28, retaining both changes and the latest CI. See the [12 December integration record](research/runs/2026-12-12-inspection-main-integration.md). PR #27 is now accepted on main; the running primary app was not redeployed by this integration.

- Native FCS inspection now rejects detected source changes across its metadata/hash reads, preventing old detector settings from being paired with a replacement file's SHA-256. Same-size overwrite/replacement regressions and the stable source/settings reference pass; native analysis retains its final hash check. See the [11 December record](research/runs/2026-12-11-fcs-inspection-stability.md) and [12 December independent review](research/runs/2026-12-12-stability-review.md), including CLI result-preservation cases and a portable synthetic demonstration. Best-effort filesystem detection; no atomic snapshot, watched folder or hardware qualification is implied.

- Up to four independently editable figure callouts/arrows, with add/select/remove, retained disabled slots, all-note preview, version-4 presets and version-1/2/3 migration. Frozen single/layout SVG/PNG records preserve every slot; text stays above arrows. See the [11 December review](research/runs/2026-12-11-multiple-annotations.md).

- Optional arrow from the existing movable figure callout: independent normalized target, live preview, version-3 presets with version-1/2 migration, and single/layout SVG/PNG preservation. Synthetic browser and independent geometry/event checks are in the [10 December record](research/runs/2026-12-10-callout-arrows.md). The initial one-pair limit was extended to four independently editable slots on 11 December; analytical batching remains separate.

- Independent multi-panel acceptance: actual scatter/histogram/overlay captures, reordering/removal, four-panel/pixel/preset limits, formatting-file round trip and fresh SVG/PNG downloads. Independent raw-event checks retain 25,000 scatter indices, full-event histograms/statistics, per-panel revisions and source hashes. See the [9 December review](research/runs/2026-12-09-layout-review.md) and [guide](FIGURE_LAYOUTS.md). The layout remains a tab-local frozen snapshot, excluded from project JSON; analytical templates and dynamic batching remain future work.

- Independent annotation acceptance: prevent vertically truncated callouts, verify actual pointer/keyboard/cancel behavior and legacy/current preset file import, and independently inspect SVG/PNG records, complete long text, original indices and full-event statistics. [8 December record](research/runs/2026-12-08-annotation-review.md).

- Optional positioned figure text: pointer drag, numeric normalized X/Y, arrow/Shift+arrow controls, cancellation, version-2 presets with legacy version-1 reading, and SVG/PNG record retention. Full-event statistics and display identities stay unchanged. [Guide](PLOT_EXPORT.md), [7 December ledger](research/runs/2026-12-07-positioned-annotations.md).

- Independent figure-export review fixed clipped captions across output dimensions, checked actual SVG vector projections and PNGs, and added a 90,000-event calculation-record reference to CI. See the [7 December acceptance](research/runs/2026-12-07-plot-export-review.md).

- Independent group-template acceptance: both keep/replace policies against 90,000 synthetic events, full masks/medians, actual headless-browser downloads and second-browser file import, fresh HTTP replay, original event indices, source provenance and one-step history. See the [6 December review](research/runs/2026-12-06-group-template-review.md) and executable `examples/verify_group_templates.py`.

- SVG/vector and high-resolution PNG figure packages with editable title/note, reusable export presets and calculation-time source/effective-gate records. Display samples and full-event statistics remain separate. [Guide](PLOT_EXPORT.md), [6 December ledger](research/runs/2026-12-06-plot-export.md).

- Reviewed one-time group application of a saved effective gate and its children: explicit keep/replace policy, full-event before/after counts, revision/review binding, atomic undo/redo and template-source provenance. [Guide](GROUP_GATE_TEMPLATES.md), [5 December ledger](research/runs/2026-12-05-group-gate-templates.md).

- Source-specific geometry overrides for range/rectangle/ellipse/polygon gates, explicit shared/sample edit scope, reset and bounded history. Descendants and Boolean membership use each source’s effective strategy; schema-7 projects, CSV/report provenance and source-specific GatingML retain the settings. See the [guide](SAMPLE_GATE_OVERRIDES.md), [4 December implementation](research/runs/2026-12-04-sample-gate-overrides.md) and [5 December independent review](research/runs/2026-12-05-sample-overrides-review.md), including an executable full-event reference and real downloaded-project replay.

- Independent source-bound group review: fresh browser download/new-session HTTP replay, exact-hash member recovery and an executable 90,000-event reference with independent masks/medians, limited display sampling and missing-member rejection. See the [4 December record](research/runs/2026-12-04-sample-groups-review.md). Source-specific geometry is documented above; reviewed template application is documented above; reusable plotting layouts and annotations are the next workflow priority.

- Named, overlapping sample groups for comparisons and reports, bound to exact FCS SHA-256 sources. Project schema 6 retains missing members across sessions; group-labelled APIs reject partial/replaced selections. Groups keep the existing shared gate strategy. See the [group guide](SAMPLE_GROUPS.md) and [3 December record](research/runs/2026-12-03-sample-groups.md).

- Graphical adjustment of saved range/rectangle/ellipse/polygon gates in their saved coordinates: whole-shape movement, corners/vertices, local drafts and explicit atomic Save/Cancel. See the [editing guide](GRAPHICAL_GATE_EDITING.md), [2 December implementation record](research/runs/2026-12-02-graphical-gate-editing.md) and [3 December independent review](research/runs/2026-12-03-graphical-independent-review.md), including fresh parent/child browser checks and full-event replay.

- Independent X/Y display Min/Max, per-axis Auto and Zoom/Pan ported onto the accepted drawing/copy implementation, retaining the copy-checkbox follow-up. See the [axis guide](AXIS_CONTROLS.md) and [1 December integration record](research/runs/2026-12-01-axis-integration.md).

- Copy-dialog child-selection checkbox stays aligned at its intrinsic control size; HTTP regression covers copy, stale dependent-delete rejection and complete undo/redo. The [1 December follow-up](research/runs/2026-12-01-gate-copy-followup.md) records validation against accepted drawing/copy PR #15.

- Ellipse and freehand drawing plus independent copying of a gate and all its hierarchical children by default. Preserve internal Boolean remapping, optional single-gate copy, destination-parent clipping and one-step undo/redo. Accepted deletion/revision safeguards and the newer FCS import fixes are retained; see the [drawing guide](DRAWING_AND_COPY.md) and [integration review](research/runs/2026-12-01-drawing-review.md).
- Decoded FCS event counts must match `$TOT × $PAR` before sample construction; malformed declarations/partial rows fail explicitly in browser and native analysis. Independent integration on accepted main and mixed-batch output checks are recorded in the [29 November ledger](research/runs/2026-11-29-count-integration.md).

- Literal FCS primary-TEXT detector/stain/keyword values in browser and native analysis, including Unicode, dollar characters and escaped separators; ambiguous duplicate keywords fail before loading. Independently reviewed from the drawing/copy stack; see the [28 November record](research/runs/2026-11-28.md).
- Boolean AND/OR/NOT of saved sibling populations, nested logical references, dependency-safe rename/delete/undo and project/GatingML replay; see the [Boolean guide](BOOLEAN_GATES.md).

- Import review with source-reported instrument/creator/acquisition fields and parameter identities.
- Explicitly unknown source-compensation history, plus safeguards against conflicting or non-finite embedded matrices.
- Import-only analysis ZIP export without a misleading empty GatingML document.
- Direct ZIP intake with expanded-data limits, per-member errors, skip reporting and archive/member provenance; synthetic fixtures verified.
- Consistent browser/native-batch rejection of conflicting or non-finite embedded matrices, with per-keyword hashes and explicit source-history uncertainty in native measurements.
- Lossless FACSDiva XML preservation, reviewed Diva 8.0/8.0.1 gate reconstruction, per-sample XML compensation and hash-bound replay; a streaming explicit-directory command supports larger experiments. See the [XML import guide](BD_XML_IMPORT.md).
- Optional full-event rectangle diagnostics with explicit bounds, transforms, matrix identities, parent denominators and source event indices. The frozen public reference's nine rectangles agree with literal replay arithmetic; stored FlowJo counts still fail qualification.
- Reviewed public-reference integration: a source-value detector also named in an active matrix now requires compensation review instead of being silently diagnosed; source scatter outside that matrix remains supported. The public example still has only 5/14 matching stored counts. See the [25 November integration record](research/runs/2026-11-25.md).
- Saved range/rectangle/polygon boundary editing and renaming, atomic descendant reparenting on rename, full-tree recalculation, and bounded session undo/redo for gate creation, edits, deletion and quadrants. Source/compensation imports reset history; final definitions replay through project/GatingML exports. See the [24 November record](research/runs/2026-11-24.md).

## Next priorities

The Boolean integration review includes an application deletion dialog, revision-bound confirmations and an explicit nonfinite NOT reference; see the [26 November record](research/runs/2026-11-26.md). The FCS identity changes from stacked [PR #10](https://github.com/Drjackxiaoyuchen/aureka-flow/pull/10) were independently integrated on 28 November. Drawing/copy [PR #9](https://github.com/Drjackxiaoyuchen/aureka-flow/pull/9) was independently reconciled with accepted main in the [1 December review](research/runs/2026-12-01-drawing-review.md), preserving deletion/revision guards and import fixes. The axis-only commit from [PR #11](https://github.com/Drjackxiaoyuchen/aureka-flow/pull/11) was independently integrated via #18, accepted on 2 December after copy follow-up #17; do not merge the old stacked import/Boolean ancestry. Preserve original branch refs and user previews.

The event-count fix from stacked PR #13 was independently integrated through [PR #14](https://github.com/Drjackxiaoyuchen/aureka-flow/pull/14); the older PR is superseded with its branch preserved. See the [29 November record](research/runs/2026-11-29-count-integration.md).

The opt-in [public LSRII-reference check](PUBLIC_REFERENCE_VALIDATION.md) separates successful byte/preprocessing/compensation checks from failed exact stored FlowJo-count agreement (5/14 matches). Boundary diagnostics locate six early events below the imported Time minimum; exact-boundary strictness cannot explain that difference. Obtain independent FlowJo memberships and verify source/settings lineage before attributing the discrepancy or claiming equivalence; polygon geometry and upstream binning remain unverified. Keep the distinct FACSMelody/Diva validation priority below.

1. Obtain a small, permitted FACSMelody/FACSChorus fixture tied to a known export version and settings. Keep private files local; record hashes and provenance. For the now-available private Diva 8.0.1 example, obtain matching nonzero vendor population statistics and verify height/width identities before claiming count equivalence. Keep software families separate.
2. Consider browser folder selection and further incomplete-write handling only if useful. ZIP intake, explicit local directory analysis and native inspection source-change detection are implemented. The latter is best-effort; watched folders, atomic snapshots and live instrument integration remain separate work.
3. One-time group application and its keep/replace policy were accepted through PR #22. Group-owned synchronization and a reusable template library remain separate extensions. Named sample selections, source-specific geometry, Boolean populations and numeric/graphical gate editing with undo are implemented. Vertex insertion/deletion, ellipse rotation, cross-parent Boolean combinations and explicit reparenting remain future extensions. Keep analytical settings and export semantics explicit.
4. The single positioned callout, optional fixed-target arrow and four-panel snapshot layout have browser acceptance. Up to four independently editable text/arrow slots are implemented. Per-sample histogram batch exports are implemented with explicit source/group review and missing/incompatible-sample blocking. Next consider reusable analytical layout templates and multi-panel sample iteration, with explicit per-panel mapping and compatibility review. Keep those separate from formatting-only presets and frozen captures. Preserve purple/mint styling, per-panel axes, source hashes and full-event statistics independently of sampling; require independently checked vendor memberships before any FlowJo equivalence claim.

Research GitHub, Hugging Face and other relevant primary public sources for the next chosen priority. Check licenses, versions, methods and evaluation evidence. Introduce models only when a defensible benchmark supports a useful benefit. Separate reported findings, synthetic checks and reproduced public-data results.

## Validation

Use the current CI commands in `.github/workflows/tests.yml`. Install the validation extra when running the complete plotting/reference suite. Add meaningful analytical reference tests for changed behavior and inspect the browser after UI changes. Publish a small, tested PR with exact validation results and material limits. Follow the user's current merge/release instructions.
