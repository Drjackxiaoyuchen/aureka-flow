# 2 December 2026 — graphical adjustment of saved gates

## Continuation and scope

Read the latest receipt `2026-12-01T063142Z-axis-integration.json`, repository instructions (no AGENTS.md found), README, feature review, daily roadmap, CI, previous ledger, recent accepted commits and open PRs. Verified origin is `https://github.com/Drjackxiaoyuchen/aureka-flow.git`. A 40-second-bounded fetch timed out; connected GitHub reads verified main `f998e5d2373cdc1424087d5fd65258e3e69ec9e9`, #17 `98aafcdc4bc33cf6856fffb495b22616dc599ec3` and #18 `6a4d5bb766f491eb9e23f4f0f6f0e683efce7885` still open with unchanged heads. Use a fresh isolated `codex/graphical-gate-editing` worktree on #18, with #17 as a transitive dependency. Preserve all existing previews/checkouts and the original cloud-backed work. During this run #17 merged at 01:09:47 UTC (`b77a062356faeb972358ed07cc3517a6d87f77e7`) and #18 at 01:15:42 UTC (`3e77b32a39ab90146faec20a673921e89d70ca10`). The resulting main tree is exactly the tested base tree `75a32df5190379af2e4d2186c397e0238ebd575d`, so publish directly against main without a code rebase or pending dependency.

Version-linked, permitted Melody/Chorus FCS and independent memberships are still unavailable. Continue the explicitly requested FlowJo-style editing priority while preserving the accepted import and numerical protections. No Python application, FCS, compensation, session, engine or dependency code changes.

## Implemented

- **Edit → Adjust on plot** displays the saved gate's parent in its own saved coordinates, independently of the main plot. Move the whole outline, resize rectangle/axis-aligned ellipse corners, move polygon vertices or adjust histogram-range endpoints.
- Gestures update a local draft and numeric fields. Save uses the existing revision-bound edit endpoint once; Cancel makes no strategy change. A canceled pointer/Escape restores that gesture's starting draft. Unbounded/invalid numeric input clears the old outline and retains the numeric editor.
- Side-by-side plot/numeric layout on wide screens, with a stacked narrow-screen layout. The saved transforms, compensation, parent and shared-strategy scope remain explicit. Preview captions identify parent counts; unsaved membership statistics are not invented.
- Retain full-event recalculation, descendant clipping, independent copies and atomic undo/redo. No new gate or transform types, model or external implementation was adopted.

## Validation evidence

- **452 Python tests / 351 subtests passed**, with only the existing Starlette TestClient deprecation warning; dependency check, four Node suites, seven JavaScript syntax checks and diff checks passed. The new geometry suite checks whole-shape translation, opposite-corner resizing/crossing, ellipse/range/vertex gestures, object isolation, busy/wrong-pointer guards, cancellation and transformed coordinates.
- Synthetic example retained published double-positive counts **501 / 7,357 / 15,795**; workflow demo passed.
- Actual browser gestures: moved the saved ellipse (binding count **18,622 → 17,761**); Undo restored the original and Redo restored the edit. The child's count initially stayed 14,044 while its parent denominator changed. Dragged a polygon vertex, canceled/reopened to confirm no save, then saved a new vertex (binding count **14,044 → 14,405**). Independent copy counts stayed **18,622 / 14,044**.
- Main axes were switched to FSC/SSC while editing the stored Expression/Binding Logicle polygon: the editor retained saved coordinates. Actual histogram endpoint adjustment preserved null Y boundaries; blanking a bound cleared the outline and restoring the field restored it. Saving the range edit and undoing it plus its temporary creation returned to four definitions.
- Browser-exported schema-5 project and GatingML were replayed over **all 30,000 events in each of three deterministic synthetic samples**. All 12 exported GatingML memberships equaled the saved strategy; six independent edited-gate references matched (closed-form ellipse and convex-polygon edge cross products intersected with the parent). Independent copied-gate masks equaled the pre-edit baseline. Source hashes and saved coordinate metadata were unchanged. This is a synthetic round trip through FlowKit, not an independent FlowJo comparison.

| Synthetic sample | Edited ellipse | Edited polygon child | Independent ellipse copy | Independent polygon copy |
| --- | ---: | ---: | ---: | ---: |
| control | 583 | 461 | 608 | 444 |
| expression | 8,289 | 6,696 | 8,709 | 6,545 |
| binding | 17,761 | 14,405 | 18,622 | 14,044 |

Evidence stays in ignored `exports/graphical-gate-editing-checks/`: command logs, browser audit, exported project/GatingML, independent replay and public research metadata. Browser automation later timed out during an optional cleanup re-import's file-chooser operation, after both range undo operations succeeded. A fresh page confirmed the four saved definitions and final counts; subsequent control of the editor was unavailable, so the final captured image shows the validated population results. Earlier actual editing, saving, cancellation, undo/redo and the side-by-side editor were visually inspected. The edited project was restored and replayed locally rather than claiming a completed second browser import.

## Primary-source scout and decisions — accessed 2 December 2026

- [FlowJo Editing Gates](https://docs.flowjo.com/flowjo/graphs-and-gating/gw-gating/gw-gatechanging/): public functional reference for vertex/whole-gate dragging and dependent statistics. Implement original Aureka geometry with explicit Save/Cancel; do not imply group ownership, one-pixel keyboard nudging, contour expansion or all FlowJo options are included.
- [FlowKit 1.2.3 source/license](https://github.com/whitews/FlowKit/tree/1.2.3) and [methods paper](https://www.frontiersin.org/journals/immunology/articles/10.3389/fimmu.2021.768541/full): BSD-3-Clause, already pinned. Reuse the existing numerical/edit/export path and test exact synthetic memberships; no upgrade or new external code. The scout also surfaced a 1.3.2 release, but not evaluated/adopted in this display change.
- [ISAC data standards](https://isac-net.org/data-standards/) and [MIFlowCyt 1.0, section 4.4](https://isac-net.org/wp-content/uploads/2026/01/miflowcyt1-0.pdf): retain precise geometric definitions, membership and stated denominators rather than making preview counts stand for a draft or a different parent. This change does not establish full GatingML conformance.
- [BD FACSMelody technical specifications](https://www.bdbiosciences.com/content/dam/bdb/marketing-documents/BD-FACSMelody-TS.pdf), four-page vendor document: lists FCS 3.1 and FACSChorus 1.0 or later. This broad software range cannot qualify an exact export version. A targeted public FlowRepository/indexed search did not identify a permitted, version-linked Melody/Chorus membership fixture; this is not an exhaustive absence claim.
- [Bioconductor flowWorkspace 4.26.0](https://bioconductor.org/packages/release/bioc/html/flowWorkspace.html): describes FlowJo workspace replay, groups, transforms and compensation; AGPL-3.0-only and R/cytolib dependency stack. Keep as a possible future independent validation environment; no code/dependency adopted or results reproduced here.
- [Hugging Face LabCompass card](https://huggingface.co/datasets/theislab/LabCompass), API revision `3c5002d8c9af70ad6b728d999719a26bef3dedfc`, last modified 8 October 2026, CC-BY-4.0: per-loop spectral-flow measurements in logicle-transformed AnnData, plus models/protocol artifacts. The card warns that loops are not cumulative and schema changes require explicit handling. It provides neither the needed BD export-version fixture nor a demonstrated benefit for manual geometry editing. Deferred; no data/model downloaded, benchmark run or assay conclusion inferred. The prior Cytek candidate was not re-evaluated without a new feature need.

## Limits and next priority

No exact-version authentic FACSMelody/FACSChorus qualification was obtained. The prior frozen public LSRII stored FlowJo-count comparison remains incomplete at **5/14**; unchanged numerical code does not resolve it. The new edited synthetic masks are not evidence of FlowJo event-level agreement.

Review this change directly against current main; #17 and #18 were accepted during the run, and no dependency remains. Do not merge the obsolete #11 ancestry. Next workflow priority: named sample groups and explicit per-sample gate overrides, followed by template application and reusable reporting layouts. Vertex insertion/deletion, rotated ellipses and optional keyboard nudging remain graphical extensions. Preserve the new 8899 preview and create a new worktree for further changes.
