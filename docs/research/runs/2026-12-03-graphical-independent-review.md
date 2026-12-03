# 3 December 2026 — independent graphical gate review

Reviewed [PR #19](https://github.com/Drjackxiaoyuchen/aureka-flow/pull/19) at `f18d9e2b080385b12cbcf1a70cedf7a929afb376` in a new `codex/graphical-review-20261203` worktree. Verified origin is `https://github.com/Drjackxiaoyuchen/aureka-flow.git`. Main was `3e77b32a39ab90146faec20a673921e89d70ca10`, with green CI; its tree equals the PR's tested base tree `75a32df5190379af2e4d2186c397e0238ebd575d`. The ten hosted push/PR checks passed on the published head. No other open PR required integration. The cloud checkout's bounded status query timed out; it and existing previews were preserved. This follow-up adds review documentation only, leaving the reviewed runtime and numerical code unchanged.

## Fresh validation

- 452 Python tests and 351 subtests passed; four Node suites, seven JavaScript syntax checks, dependency consistency and diff checks passed. The existing Starlette TestClient deprecation warning remains.
- The synthetic walkthrough retained double-positive counts 501 / 7,357 / 15,795; the native workflow demo completed with its explicitly synthetic, metadata-limited result label.
- Fresh Chrome inspection on an isolated local service: created a rectangle parent and child in the 30,000-event synthetic control sample. Moving the parent updated draft fields only. Cancel/reopen restored the original bounds. Saving changed parent count 27,189 → 18,989 and child count 14,764 → 10,292. Undo restored both original counts and Redo restored both edited counts. The parent preview displayed 25,000 of 30,000 events and explicitly required Save to recalculate.
- Independently reconstructed the displayed final coordinates below. Direct NumPy inequalities and exported/reparsed GatingML matched all six full-event memberships across three samples, including original event indices. Finite X/Y denominators were 30,000 for every sample; FCS SHA-256 values matched the deterministic originals.
- Independently replayed the earlier browser-exported schema-5 ellipse/polygon project: all twelve sample/gate GatingML masks and independent closed-form ellipse / convex-polygon references matched, intersected with each saved parent. This uses existing transforms and tests geometry independently; it is not an independent implementation of those transforms or a FlowJo comparison.
- The fresh browser reported Project JSON export, but automation timed out awaiting the download handle. No newly downloaded file was recovered, so the coordinate reconstruction above is not claimed as a fresh browser-file round trip. The earlier exported synthetic project was available and replayed. No private inputs were opened or uploaded.

| Synthetic sample | Edited parent | Clipped child | Parsed / finite X,Y |
| --- | ---: | ---: | ---: |
| control | 18,989 | 10,292 | 30,000 / 30,000 |
| expression | 19,008 | 10,416 | 30,000 / 30,000 |
| binding | 18,975 | 10,339 | 30,000 / 30,000 |

### Reproduce the coordinate case

Run `python examples/analyze_synthetic.py` to generate the fixed example FCS files, or use `aureka_flow.demo.demo_files()` to load the same bytes into `AnalysisEngine`. Choose FSC-A and SSC-A, both linear, with source values / no added compensation. Create **Review parent**, a root rectangle with bounds `[50000, 120000, 15000, 65000]`; create **Review child** under it with bounds `[65000, 100000, 25000, 50000]`. Edit the parent to `[77812.03539062501, 147812.035390625, 15000, 65000]`. Gate movement does not translate child coordinates.

The independent parent predicate is `(x >= 77812.03539062501) & (x < 147812.035390625) & (y >= 15000) & (y < 65000)`. Intersect it with `(x >= 65000) & (x < 100000) & (y >= 25000) & (y < 50000)` for the child. Compare Boolean membership arrays, not only counts. Inspect `numpy.flatnonzero(mask)` to preserve acquired event order. Local ignored review receipts retain source hashes, membership-index hashes and the screenshot.

## Focused source review — accessed 3 December 2026

1. [FlowJo v10 Editing Gates](https://docs.flowjo.com/flowjo/graphs-and-gating/gw-gating/gw-gatechanging/) documents whole-gate/vertex dragging and descendant statistics. Functional reference only; original Aureka code retains explicit Save/Cancel. Documentation is copyrighted; no implementation copied. Group ownership and keyboard nudging are separate features.
2. [Plotly JavaScript events](https://plotly.com/javascript/plotlyjs-events/) documents `plotly_relayout`. Retain the existing overlay synchronization; no dependency change. Plotly.py 6.9.0 is the local validation package, not a claim about the JavaScript bundle version. Plotly.js is MIT licensed; this review copied no upstream code.
3. [FlowKit 1.2.3 source](https://github.com/whitews/FlowKit/tree/f1c3726c85cf312b9fdc12670a2783b2ef33ab25) and its [BSD-3-Clause license](https://github.com/whitews/FlowKit/blob/f1c3726c85cf312b9fdc12670a2783b2ef33ab25/LICENSE) were verified through the public tag API and pinned license. Retain the existing engine and full-event GatingML replay. The previously cited methods-paper URL was unavailable during this run and was not treated as newly inspected evidence. No upgrade adopted.
4. [BD FACSMelody quick reference](https://www.bdbiosciences.com/content/dam/bdb/marketing-documents/BD-FACSMelody-FACSChorus-Quick-Reference-Guide.pdf), 17 pages, explicitly covers **FACSChorus 3.0** on page 2. Pages 5–8 distinguish pre-sort recording, optional sort recording, compensation, index sort and exported sort reports. Vendor documentation, not redistributable software. Keep those provenance/denominator distinctions; the document supplies no permitted raw FCS plus independent event-mask fixture. The full user guide is referenced through the software Help menu, not newly accessed here.
5. [Hugging Face aquatic cytometry card](https://huggingface.co/datasets/Zenodo-ML/Aquatic-Flow-Cytometry-Inter-Laboratory-Calibration/blob/9f867d77533f061ef9cecc2362a8b70539a54ad8/README.md), revision `9f867d77533f061ef9cecc2362a8b70539a54ad8`, updated 26 November: a Zenodo mirror describing calibrated scatter in Parquet, Mie-model fitting and R ≥4.5.0 workflows. Card declares `license: other`. It does not demonstrate the original vendor export/gating contract required here; provenance and the upstream license would need further review before reuse. Deferred without downloading data, running calibration or adopting code. A bounded FACSMelody-name dataset API search returned no entries; this is not an exhaustive public-data absence claim.

## Compatibility limits and remaining queue

Fresh frozen public LSRII / FlowJo 10.6.2 qualification still exits 1: byte/event order, embedded compensation arithmetic, native batch values and source hashes pass, but only **5/14** saved gate counts match, maximum difference **690**. Nine literal rectangle diagnostics have zero membership mismatches. Do not adjust gates or tolerances to hide the unresolved comparison.

Exact-version authentic FACSMelody/FACSChorus exports with independent counts/memberships remain needed. The private Diva family and its statistics comparison remain separate. No live-instrument interface or Prism authentication, database, unrelated module or remote service was changed. This is a tool-front-end release, not a Prism deployment.

Finish review/CI of #19 before another feature. Next product priority is named sample groups with explicit reviewed per-sample gate overrides, then analysis templates and reusable multi-panel reports. Check the implementation first; Boolean gates, numeric editing/history, graphical drafts and independent display-axis ranges already exist.
