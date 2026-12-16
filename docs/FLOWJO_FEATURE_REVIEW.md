# FlowJo workflow review and Aureka Flow v0.4

Reviewed 5 November 2026 against official FlowJo documentation. These are established workflow features, not a usage-based popularity ranking. Aureka implements a focused subset for expression-versus-binding experiments; it is not a FlowJo replacement or a claim of numerical equivalence with every FlowJo workflow.

| Documented FlowJo feature | Why it helps yeast display | Added in Aureka Flow v0.4 |
| --- | --- | --- |
| [Backgating and ancestry](https://docs.flowjo.com/flowjo/graphical-reports/graph-options-and-annotation/) | Check where a selected expression/binding population lies on scatter or other detectors. | Purple selected events over a gray ancestor, on dot plots or shared-bin histograms. Full gate counts remain unchanged. Rare foreground populations are sampled independently of the background. |
| [Histogram overlays](https://docs.flowjo.com/flowjo/graphical-reports/graph-options-and-annotation/le-overlays/) and [Y scaling](https://flowjo.com/docs/flowjo10/graphical-reports/graph-options-and-annotation/le-graphdef) | Compare binding distributions among expressers across controls, rounds or clones. | Count, area and modal normalization; 32–512 shared bins; lines or fills; legends with finite-event counts; annotated PNG downloads. |
| [Batch analysis and tables](https://docs.flowjo.com/flowjo/getting-acquainted/fj-batching/) | Export recovery and frequency at every gate across multiple samples. | An all-populations table and CSV with paths, parent/total fractions, channel medians, source hashes and transform settings. The analysis ZIP can include this table. |

The app already applied one shared gate strategy across compatible samples, supported nested gates and quadrants, and exported projects, GatingML, event CSVs and statistics. The additions above make inspection and reporting easier without changing the numerical gate definitions.

## How the new displays are calculated

- **Backgating:** selected event membership comes from the saved FlowKit gate strategy. Context must be a strict ancestor. Dot plots show at most 25,000 finite pairs per layer; each layer is sampled independently. Counts and exports use all selected events. Histograms use full finite data with identical edges for foreground and ancestor; percentage bins use the finite ancestor as their denominator.
- **Overlay counts:** each bin contains its full event count. **Area:** `100 × bin count / finite population count`. **Modal:** `100 × bin count / largest bin count`. All samples share edges. Area/modal compare shapes and do not preserve absolute yield; no smoothing or automatic threshold fitting is applied.
- **All-population table:** each sample is analyzed independently using the shared saved strategy. A row's parent fraction uses its own saved parent, not the currently displayed population. Medians use the chosen channel transforms and exclude nonfinite channel values. Overlapping populations must not be summed as a partition.

The synthetic reference still returns 501, 7,357 and 15,795 double-positive events for the three demo samples. Tests additionally check rare-event backgating, valid ancestry, shared-bin normalization, table denominators, empty populations, CSV/ZIP contents and session isolation.

## Saved-gate editing, 24 November 2026

The current app adds **Edit** beside each saved population and **Undo gate / Redo gate** above the tree. Range/rectangle bounds and polygon vertices can be edited numerically in their saved coordinate system; a rename updates direct child references atomically. Parent, gate kind, detector names, transforms and compensation are retained. The updated strategy invalidates all sample result caches; descendants, statistics and exports are recomputed from full events. History stores only gate definitions, up to 20 changes within 2 MiB per session, and resets at project/XML imports or workspace clearing.

[FlowJo Editing Gates](https://docs.flowjo.com/flowjo/graphs-and-gating/gw-gating/gw-gatechanging/) and [Graph Window undo/redo](https://docs.flowjo.com/flowjo/graphs-and-gating/gw-overview/) were functional references, accessed 24 November 2026. Original Aureka implementation; no FlowJo source/assets copied. This is numeric editing, not FlowJo's full graphical handle/drag interface. It does not establish cross-software gate equivalence.

## Current drawing, copying and axes, 1 December 2026

The accepted drawing workflow now includes ellipses, freehand polygons and independent gate-branch copying with children selected by default; see [Drawing and copying](DRAWING_AND_COPY.md). This branch adds independent X/Y display Min/Max, per-axis Auto and Zoom/Pan to that workflow; see [Axis controls](AXIS_CONTROLS.md) and the [integration record](research/runs/2026-12-01-axis-integration.md). Display windows use the chosen transformed coordinates and leave analytical gates and full-event statistics unchanged. The axis integration and copy-checkbox follow-up were accepted via #18 and #17 on 2 December.

[FlowJo data transformation](https://docs.flowjo.com/flowjo/graphs-and-gating/gw-transform-overview/) was a public functional reference, accessed 1 December 2026. Aureka uses its own interface and implementation. These additions do not implement every FlowJo scale, graphical editing tool or workspace convention and do not establish numerical equivalence.

## Graphical saved-gate adjustment, 2 December 2026

The saved-gate editor now provides **Adjust on plot** using the gate's parent and saved coordinate/compensation settings. Whole gates, rectangle/ellipse corners, polygon vertices and histogram endpoints can be dragged as local drafts; explicit Save recalculates full-event results in one undoable step. The numeric editor remains available for unbounded geometry. See the [editing guide](GRAPHICAL_GATE_EDITING.md) and [validation record](research/runs/2026-12-02-graphical-gate-editing.md). The base includes the accepted axis integration #18 and copy follow-up #17.

## Named sample selections, 3 December 2026

**Compare samples → Save checked as group** stores overlapping named selections by exact FCS SHA-256. Apply restores all saved members; missing sources remain visible and block whole-group application. Projects retain groups and group-labelled analysis/report exports validate complete membership. These are manual selection groups using the existing shared gate strategy, without group-owned gates. Per-source adjustments were added on 4 December, as described below. See the [group guide](SAMPLE_GROUPS.md) and [validation ledger](research/runs/2026-12-03-sample-groups.md). [FlowJo Groups](https://docs.flowjo.com/flowjo/workspaces-and-samples/ws-groups/) was the public functional reference, accessed 3 December 2026; no vendor code or assets were copied.

## Per-source gate geometry, 4 December 2026

The geometric editor now offers **Shared default** and **This sample only**. Source-specific adjustments retain the gate’s name, hierarchy, axes, transforms and compensation, change full-event membership for that FCS SHA-256, and recalculate descendants and Boolean dependents. Markers distinguish adjusted populations and comparisons; reset returns to the shared geometry. Project schema 7 and per-source GatingML/report exports retain the effective settings. See the [guide](SAMPLE_GATE_OVERRIDES.md) and [validation ledger](research/runs/2026-12-04-sample-gate-overrides.md). This is original Aureka code using the existing FlowKit engine, with [FlowJo’s public sample-adjustment behavior](https://flowjo.com/docs/flowjo11/analysis-tree-2) as a functional reference. It does not add FlowJo group ownership or workspace round-trip support.

## Reviewed group application, 5 December 2026

**Saved populations → Apply gate to group…** copies saved effective geometry from a source to the other exact FCS sources in a named group, including children by default. Keep/replace choices are explicit, target counts are reviewed first, and the application is one undoable change. Shared names, hierarchy, axes, transforms, compensation and Boolean definitions retain their settings. Schema-8 projects and exports record the immediate template-source hash. See the [guide](GROUP_GATE_TEMPLATES.md) and [validation ledger](research/runs/2026-12-05-group-gate-templates.md). [FlowJo group application](https://docs.flowjo.com/flowjo/workspaces-and-samples/ws-groups/ws-gatecopying/) and [copy/paste choices](https://docs.flowjo.com/flowjo/faq/tech-copypaste/) were functional references, accessed 5 December 2026. Original Aureka code implements a one-time snapshot; FlowJo’s group ownership, live synchronization and workspace equivalence remain separate.

## Reusable figure export, 6 December 2026

Explore and comparison plots now offer SVG/vector or high-resolution PNG with title/note editing and reusable formatting presets. ZIP packages retain the image hash, rendered figure, calculation-time effective gates, source hashes, transforms, compensation mode, current axis windows and displayed event identities. SVG conversion retains the existing display sample; histogram/statistics calculations stay full-event. See [export guide](PLOT_EXPORT.md) and [validation ledger](research/runs/2026-12-06-plot-export.md). [FlowJo publication export](https://docs.flowjo.com/flowjo/graphical-reports/export-output-and-printing/le-publication/) was a public functional reference; original Aureka code uses the existing local Plotly renderer. This does not add FlowJo’s multi-panel Layout Editor, physical DPI guarantees, PDF/TIFF export or numerical equivalence.

## Positioned figure text, 7 December 2026

The shared export dialog now supports one optional text callout with pointer dragging, numeric X/Y and arrow-key adjustments. Positions use normalized plot-area coordinates, independent of detector values. Version-2 presets and SVG/PNG figure records retain the literal text and position; version-1 presets load with the callout disabled. Automatic captions, saved gates and analytical statistics retain their settings. See the [export guide](PLOT_EXPORT.md) and [validation ledger](research/runs/2026-12-07-positioned-annotations.md). [FlowJo's Layout Text Tool](https://flowjo.com/docs/flowjo10/graphical-reports/graphic-and-drawing-tools/le-texttool) was a public functional reference, accessed 7 December 2026. This original implementation does not add its multiple layout objects, FJML formulas, rich text, rotation, locks or multi-panel Layout Editor.

## Multi-panel snapshots, independently checked 9 December 2026

Capture up to four Explore/Compare plots, arrange one/two columns and retain independent per-panel sources, axes, effective gates, sampling identities and statistics. The SVG compositor scopes local IDs/references; browser Canvas produces PNG, with strict grid-formatting presets. Actual capture/reorder/remove/limits, formatting-file round trip, fresh SVG/PNG provenance and visual/console inspection passed with deterministic synthetic data. The accepted complete-callout guard remains in the capture path. See the [guide](FIGURE_LAYOUTS.md) and [independent acceptance](research/runs/2026-12-09-layout-review.md).

[FlowJo Layout Grids](https://flowjo.com/docs/flowjo10/graphical-reports/graph-options-and-annotation/le-grid) and [Simple Batch](https://flowjo.com/docs/flowjo10/graphical-reports/le-iteration/le-simplebatch) were public functional references, rechecked 9 December 2026. Original Aureka code implements frozen independent snapshots. Live object links, linked axes, workspace/layout round trips, dynamic batching and analytical template libraries remain separate extensions. Synthetic figure checks do not establish vendor numerical equivalence.

## Optional callout arrow, 10 December 2026

The existing movable text can point to an independently set normalized picture position. Preview, formatting presets and single/layout SVG/PNG records retain both positions; moving the label leaves the target fixed. Version-1/2 presets do not gain an arrow on import. See the [export guide](PLOT_EXPORT.md) and [synthetic browser/geometry review](research/runs/2026-12-10-callout-arrows.md). [FlowJo's v10 Line/Arrow Tool](https://www.flowjo.com/docs/flowjo10/graphical-reports/graphic-and-drawing-tools/le-linetool), accessed 10 December 2026, informed the functional goal. Original Aureka code adds one callout-linked arrow per plot, not FlowJo's free drawing/rotation/style/duplicate object toolbox or data-bound annotations.

## Multiple callouts, 11 December 2026

Up to four text/arrow slots can be independently selected, edited, moved, hidden and removed. Version-4 presets and single/layout exports retain every slot; disabled notes stay in records, while removed notes are discarded. The selected label is raised in the position preview; final labels draw in slot order above all arrows. See the [guide](PLOT_EXPORT.md) and [independent browser/event record](research/runs/2026-12-11-multiple-annotations.md). FlowJo's public v10 [text](https://www.flowjo.com/docs/flowjo10/graphical-reports/graphic-and-drawing-tools/le-texttool) and [multiple-object](https://flowjo.com/docs/flowjo10/graphical-reports/graphic-and-drawing-tools/le-multielements) documentation, accessed 11 December 2026, informs the goal. This original bounded editor does not implement its multi-selection/batch styling, rich text, arbitrary shapes, analytical formulas or live layout linkage.

## Useful future additions

The [15 December population-statistics addition](POPULATION_STATISTICS.md) provides arithmetic means and explicit per-axis finite denominators in the all-populations JSON/CSV/ZIP table. Calculations use all finite selected event values after the selected preprocessing/compensation/axis transform; existing medians and fraction denominators are retained. [FlowJo's statistic definitions](https://docs.flowjo.com/flowjo/workspaces-and-samples/ws-statistics/ws-statdefinitions/), accessed 15 December 2026, describe mean/median and graph-space binning. Aureka does not reproduce that binning or claim vendor-equivalent means; no proprietary source or assets were copied.

Boolean AND/OR/NOT of saved sibling populations is now implemented with nested references, editable operands, dependency-aware rename/delete/undo and full-event project/GatingML replay. See the [Boolean guide](BOOLEAN_GATES.md) for parent/denominator rules and limitations. [FlowJo Boolean Gates](https://docs.flowjo.com/flowjo/graphs-and-gating/advanced-gates/ws-boolean/) was a functional reference, accessed 25 November 2026; this does not claim FlowJo event-level agreement.

1. **Extended Boolean workflows:** cross-parent combinations and optional generation of marker combinations need additional review and explicit scope rules.
2. **Group ownership and synchronization:** reviewed one-time group application, keep/replace policy and per-source geometry are implemented. Group-owned defaults, live synchronization, reusable template libraries and cross-project template selection need separate review.
3. **Graphical editing extensions:** vertex insertion/deletion, rotated ellipses, keyboard nudging and explicit reparenting would complement the implemented drag and numeric editors.

These candidates remain unfinished. See the [user guide](TUTORIAL.md) for the features available now.
