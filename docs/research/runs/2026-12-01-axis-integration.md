# 1 December 2026 — independent axis controls on accepted drawing/copy

## Trigger and scope

The user asked to implement FlowJo-style functionality directly. Continue with original Aureka implementation of publicly described workflows, using existing licensed components. No FlowJo program code, artwork or proprietary assets were obtained or copied. This bounded change completes the user's requested flexible X/Y controls on the current drawing/copy workflow; it does not claim all FlowJo features are finished.

Verified origin: `https://github.com/Drjackxiaoyuchen/aureka-flow.git`. Current main is `f998e5d2373cdc1424087d5fd65258e3e69ec9e9`, which includes reviewed drawing/copy PR #15 and its inverse-covariance numerical protection. Base this isolated branch on copy-checkbox/API follow-up #17 (`98aafcdc4bc33cf6856fffb495b22616dc599ec3`) so that the preview includes its checked-by-default child-copy option. The eventual PR is dependent on #17. Port only axis commit `37413a49c2c4a0e8d2d561049b000bf2214abf10` from #11, resolving stylesheet/cache-key/ledger conflicts and retaining accepted revision/deletion handling. Do not merge the old stacked import ancestry. Original branches and the primary/cloud checkouts remain intact.

## Behavior

- Separate X/Y display Min/Max, negative/scientific-notation support and validation before either range changes.
- Auto X, Auto Y, Auto both axes, actual box zoom and pan, with fields updated from Plotly relayout events.
- Coordinate-scoped windows across compatible sample/population redraws, keyed by detector, active transform parameters, compensation choice and axis orientation. Histogram/overlay heights use separate count/percent/area/modal contexts.
- Display navigation changes neither full-event results nor saved gate coordinates. Drawing after navigation uses the currently rendered transformed coordinates.
- Page-local history is bounded to 64 windows and resets on reload. Analytical project JSON retains gates/source hashes and does not serialize the display window. No backend, numerical engine, dependency, FCS, compensation or session changes.

## Validation reproduced in this integration

- 452 Python tests and 351 subtests passed; existing Starlette TestClient deprecation warning only. Three Node suites (intake/gating/axis ranges), six JavaScript syntax checks, dependency check and diff check passed.
- Synthetic example retained published double-positive counts 501 / 7,357 / 15,795; workflow demo passed.
- Fresh browser preview on loopback 8898, synthetic data only: restored four gate definitions with matching source references; manual X 0.3–0.8 and Y 0.2–0.9; sample switching retained ranges and original/copy counts (binding 18,622 / 14,044; control 608 / 444). An invalid X minimum was refused; Auto X preserved the chosen Y range.
- Actual native box zoom and pan changed the range fields without creating gates. A rectangle drawn after navigation mapped to X 0.4220545226820288–0.5562947796156722, Y 0.5964528949581777–0.7665970352094199 and selected 1,204 synthetic events. Saving it added one definition; undo restored the prior four.
- Histogram Y 0–2,000 counts stayed distinct from percentage height. Overlay area Y 0–10 stayed distinct from event counts. Returning to a context restored its own range.
- Browser-exported schema-5 project retained exactly the original four gate definitions and all metadata/source hashes except newly generated server-session IDs. Browser console had no errors/warnings. Screenshot, exported project and command logs stay in ignored local artifacts.
- Python application files are byte-identical to accepted main. The prior public LSRII qualification remains incomplete (5/14 stored FlowJo counts); it was not rerun for this display-only port. No new authentic FACSMelody/FACSChorus qualification or FlowJo event-level agreement is claimed.

## Primary references and decisions (accessed 1 December 2026)

- [FlowJo data transformation](https://docs.flowjo.com/flowjo/graphs-and-gating/gw-transform-overview/): public functional reference for independent axis scales/customization. Retain explicit Linear, Logicle and GatingML Asinh conventions; do not label Aureka Logicle as identical to FlowJo Biex.
- [Plotly JavaScript axes](https://plotly.com/javascript/axes/): `range` and `autorange` are display properties. Use the already-installed Plotly dependency; no new dependency or external code/assets adopted.
- [Plotly event handlers](https://plotly.com/javascript/plotlyjs-events/): capture emitted relayout updates for zoom/pan, with tests for both range-array and indexed-range forms.
- [Original axis review](2026-11-26-axis-controls.md): retain historical validation as historical; this record identifies checks reproduced on the accepted drawing/copy lineage.

## Next priority

Review the dependent axis integration and #17, then make saved gates editable directly on the plot (move vertices/whole shapes) with atomic history and explicit saved coordinates. Named sample groups/per-sample overrides and reusable reporting layouts remain additional FlowJo-style workflow gaps. Version-bound BD fixtures and independent reference memberships remain analytical qualification needs.
