<img src="aureka_flow/static/assets/aureka-logo.png" alt="Aureka" width="190">

# Aureka Flow

[![Tests](https://github.com/Drjackxiaoyuchen/aureka-flow/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Drjackxiaoyuchen/aureka-flow/actions/workflows/tests.yml)
![Python 3.11 or 3.12](https://img.shields.io/badge/Python-3.11%20%7C%203.12-4200AC)
[![FlowKit 1.2.3](https://img.shields.io/badge/FlowKit-1.2.3-6FC0A9)](https://github.com/whitews/FlowKit/releases/tag/1.2.3)

A browser flow-cytometry workspace for **FCS upload, manual gating, sample comparison and downloadable analysis**, built on [FlowKit](https://github.com/whitews/flowkit). Run it locally or host one server for visitors. The interface uses Aureka's purple and mint palette.

**v0.5 consolidates yeast-facs-workflow into Aureka Flow.** Acquisition QC, experiment metadata and replicate/batch checks, offline reports, reproducible batch processing and decoded-count linkage now live in this repository and install together. Start with the [experiment workflow guide](docs/workflows/README.md).

Upload FCS files, choose channels, drag rectangles or click polygon corners, then download your analyzed data. Every browser has its own workspace.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Drjackxiaoyuchen/aureka-flow)

**Want a shared web app?** [Deploy the server](docs/DEPLOYMENT.md) or run `docker compose up --build -d` and open **http://localhost:8080**. Visitors use a browser and do not install Python. The Render button sets up hosting in your account; it is not a live app link.

[Features](#features) · [Quick start](#quick-start) · [Documentation](#documentation) · [Code examples](examples/README.md) · [Validation](#compare-with-a-human-flowjo-workspace) · [Contributing](CONTRIBUTING.md)

![Aureka Flow: inspect events, define populations and compare binding. All plotted data are synthetic.](aureka_flow/static/assets/tutorial-overview.png)

**New to the app? Start with the [documentation and six-part learning path](docs/README.md).** The [complete tutorial](docs/TUTORIAL.md) includes a ten-minute demo, illustrated gates, exact reference counts, guidance for real yeast-display experiments and troubleshooting. The same guide opens locally from **User & analysis guide** in the app.

[Download the synthetic gate project](docs/tutorial-project.json) · [Check the demo results](docs/DEMO_RESULTS.md) · [Browse the editable figures](aureka_flow/static/assets/)

## Features

| Task | Available in Aureka Flow v0.5 |
| --- | --- |
| Inspect FCS | Whole-page FCS/ZIP drop/upload, sample switching, detector/stain labels, metadata and SHA-256 provenance. |
| Review instrument imports | Source-reported cytometer/creator, parameter identities and embedded-matrix diagnostics; [BD import guide](docs/BD_FCS_IMPORT.md). |
| Preserve instrument gates | Original FACSDiva XML, hierarchy, scales and compensation; reviewed Diva 8.0/8.0.1 gate reconstruction and [streaming directory analysis](docs/BD_XML_IMPORT.md). |
| Choose a plot | Density dot plot, plain dot plot or a full-event, single-channel histogram; counts or percentages and 32–512 bins. |
| Draw populations | Drag rectangles, ellipses or histogram ranges; click polygon vertices or use the dedicated Freehand tool. Save beside the plot and create nested populations. |
| Adjust saved gates | Edit → Adjust on plot: move gates, resize rectangles/ellipses, move polygon vertices or range endpoints; explicit Save/Cancel and undo/redo. [Editing guide](docs/GRAPHICAL_GATE_EDITING.md). |
| Adjust one sample | Edit scope → This sample only; source-bound geometry, dependent counts, reset to shared and undo/redo. [Per-sample gates](docs/SAMPLE_GATE_OVERRIDES.md). |
| Copy gate branches | Copy a gate and its children by default, choose a destination parent, or copy a single gate; independent definitions and one-step undo/redo. [Drawing/copy guide](docs/DRAWING_AND_COPY.md). |
| Apply gates to a group | Preview a saved gate and its children on a named group; keep or replace source adjustments, then apply in one undoable step. [Group gate guide](docs/GROUP_GATE_TEMPLATES.md). |
| Combine populations | AND/OR/NOT of saved sibling populations, editable operands, full-event counts, dependency-aware deletion and undo/redo; [Boolean guide](docs/BOOLEAN_GATES.md). |
| Analyze expression × binding | Four threshold quadrants plus an overlapping Expression+ range population. |
| Choose coordinates | Any FCS channel on X/Y, swap axes, independent Linear/Logicle/Asinh scales and manual display ranges with Auto/Zoom/Pan; each gate retains its own settings. [Axis controls](docs/AXIS_CONTROLS.md). |
| Backgate a population | Inspect selected events over an ancestor on any dot-plot axes or a shared-bin histogram; counts and downloads keep the selected population. |
| Compensate | Choose source values, a compatible embedded FCS detector-subset matrix or reviewed, hash-bound XML compensation, applied once. |
| Organize sample groups | Save overlapping, hash-bound sample selections, apply them to comparisons, replace members and retain missing-source diagnostics. [Sample groups](docs/SAMPLE_GROUPS.md). |
| Compare samples | Full-event histogram overlays with count/area/modal scaling, shared bins, lines/fills, legends and annotated PNG export. |
| Report a gating tree | All samples × all saved populations, with counts, parent/total fractions, transformed medians and full paths; CSV also includes arithmetic means and per-axis finite denominators. [Statistics guide](docs/POPULATION_STATISTICS.md). |
| Review acquisition QC | Time/clock consistency, backward steps and non-finite detector counts; diagnostics do not remove events. |
| Report an experiment | User-declared condition/replicate/batch metadata, comparability warnings and offline HTML/JSON/ZIP reports from exact saved gate membership. |
| Run a reproducible batch | Explicit processing and sample manifests, source-bound external QC masks, fresh outputs and file-hash receipts via `aureka-flow-workflow`. |
| Link decoded sort-seq counts | Explicit sample/bin/sequencing/variant identities with missing counts and read denominators preserved. |
| Export editable figures | SVG vector points/gates/axes or high-resolution PNG, editable title/note, up to four independently editable text/arrow callouts with numeric X/Y and keyboard controls, reusable export presets and a ZIP figure record with source hashes. [Export guide](docs/PLOT_EXPORT.md). |
| Batch sample figures | Reviewed per-source SVG/PNG histograms with common comparison axes/bins and source-bound records; [batch guide](docs/HISTOGRAM_BATCH.md). |
| Save and reproduce | Gate-project JSON, GatingML, event/statistics CSVs and plot PNGs. |
| Download an analysis | One ZIP containing statistics, optional gated events, project, GatingML and a provenance manifest. |
| Share a server | Per-browser sessions, idle expiration, configurable budgets and Docker/Render deployment. |
| Check saved human gates | Optional FlowJo-workspace replay with count/frequency differences and source hashes. |

FlowKit **1.2.3** supplies the numerical gate engine. Aureka Flow provides the browser interface and focused workflow above. The wider toolkit has additional APIs and analyses; see the official [FlowKit documentation](https://flowkit.readthedocs.io/en/latest/) when working directly in Python.

The [FlowJo workflow review](docs/FLOWJO_FEATURE_REVIEW.md) explains the v0.4 additions, official references, calculation conventions and remaining candidates.

[Multi-panel figure layouts](docs/FIGURE_LAYOUTS.md) capture up to four independent plots, reorder them and export SVG/PNG with complete per-panel records. Actual browser capture, formatting-file round trips and fresh downloads were independently checked with synthetic data; see the [9 December acceptance](docs/research/runs/2026-12-09-layout-review.md).

## Quick start

Requires **Python 3.11 or 3.12**. Works with a local browser on macOS, Linux or Windows.

```sh
git clone https://github.com/Drjackxiaoyuchen/aureka-flow.git
cd aureka-flow
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
python -m aureka_flow
```

On Windows, use `py -3.11 -m venv .venv` and `.venv\Scripts\Activate.ps1` for the virtual environment. After installation, `aureka-flow` also starts the app.

The browser opens at **http://127.0.0.1:8765**. Keep the terminal open while using the app. Press Control-C to stop it. To choose another port:

```sh
python -m aureka_flow --port 8766 --no-browser
```

On macOS, you can instead double-click **Setup Aureka Flow.command**, followed by **Start Aureka Flow.command**. The setup script installs the tested dependency lock file.

To practice drawing without experimental files, double-click **Practice Aureka Flow.command**, or run `python -m aureka_flow --port 8772 --practice`. It opens a separate browser workspace with synthetic FCS data, expression/binding axes and drawing instructions. Keep the server's terminal window open; rerun the launcher if the local server has stopped.

## Use the workspace

**Have an instrument XML export?** Upload matching FCS files, then choose **Import gates · XML**. Preserve the original source or review its worksheet/compensation before reconstructing gates. Save the project to retain the XML, gate hierarchy, original coordinates, scales and sample hashes. Read the [FACSDiva XML guide](docs/BD_XML_IMPORT.md) for reconstruction limits and large-experiment analysis; counts still need comparison with your original FACSDiva statistics.

1. Click **Upload FCS** or drop `.fcs` files or ordinary `.zip` archives containing FCS files anywhere in the window. You can upload from the analyzer or the validation page. ZIP intake reports skipped non-FCS items and per-member errors; see the [import guide](docs/BD_FCS_IMPORT.md) for limits and provenance.
2. Choose the X/Y channels and display scales. For yeast-display work, gate the relevant cells and singlets first, then assign expression and binding channels according to your staining panel.
3. Choose **Rectangle** and drag across the plot, or choose **Polygon**, click its corners and click **Finish polygon** (or press Enter). Freehand dragging also works. Undo removes a corner; Escape cancels.
4. Name the population in the editor beside the plot and click **Save population**. It is selected automatically. Draw a child gate there, or select **All events** to start another top-level gate.

For a **histogram**, choose **Plot type → Histogram**, set **X axis · Channel** to any detector (for example FSC-A or Binding-A), and choose the X scale. Y can show **Event count** or **Population events (%)**. Drag horizontally across a range, name it and click **Save population**. The gate uses only the channel range, independently of histogram bins or Y normalization. Select **All events** to see the saved range over the whole distribution. Switch back to a dot plot to choose two channels or draw polygon/rectangle gates.

For **backgating**, select a saved population and choose an ancestor under **Backgating**. Change the axes to inspect where that population lies. Purple marks selected events; gray marks the ancestor. Turn backgating **Off** to draw new gates.

In **Compare samples**, choose **Y normalization**, shared bins and line/fill appearance. **Table scope → All populations** reports the full gating tree across checked samples. **Export table · CSV** downloads that scope; **Download analysis · ZIP** also includes `all-populations.csv` when this scope is selected. Event CSVs still contain only the chosen comparison population.
5. Use **Compare samples** to inspect distributions and population statistics across compatible samples. Check the samples, choose **Save checked as group**, then select a saved group and **Apply group** to reuse its exact sources. See the [sample-group guide](docs/SAMPLE_GROUPS.md).

The **Try synthetic demo data** button generates three deterministic samples in memory. They contain simulated scatter and fluorescence signals and are clearly labeled as synthetic. They are useful for trying the workflow and are not experimental measurements. No raw experiments or user data are bundled in the repository.

![Aureka Flow server with a saved polygon gate and full-event population counts. All data shown are synthetic.](aureka_flow/static/assets/workspace-gating.jpg)

*Server workspace with a saved polygon. Click corners, finish, save, then download the analyzed population.*

## Documentation

| Resource | Purpose |
| --- | --- |
| [Server deployment](docs/DEPLOYMENT.md) | Run a shared upload → gate → download web app with isolated browser sessions. |
| [Documentation index](docs/README.md) | Choose a starting point and follow the six-part learning path. |
| [User and analysis guide](docs/TUTORIAL.md) | Learn upload, transforms, parent/child gates, controls, interpretation and exports. |
| [Worked code example](examples/README.md) | Run the same analysis in Python and generate an offline interactive figure and statistics. |
| [Synthetic reference results](docs/DEMO_RESULTS.md) | Check every saved population against exact demo counts. |
| [Human-workspace comparison](#compare-with-a-human-flowjo-workspace) | Replay an existing strategy on matching FCS files. |
| [Experiment workflows](docs/workflows/README.md) | Acquisition QC, replicate/batch reports, batch CLI and sort-seq linkage, consolidated from yeast-facs-workflow. |
| [Contributing](CONTRIBUTING.md) | Report a problem, run checks or update the guide. |

![Aureka Flow's sample-comparison interface using synthetic data only.](aureka_flow/static/assets/workspace-comparison.jpg)

*Actual application screenshot. The samples and results shown are synthetic.*

The browser workflow and the Python example share the same saved tutorial gates. To run the example from an installed source checkout:

```sh
python examples/analyze_synthetic.py
```

Open the resulting `exports/synthetic-walkthrough/interactive-analysis.html` in a browser. It bundles Plotly locally and includes the sampled scatter alongside full-event comparison histograms. Statistics, source hashes and the project JSON are saved next to it. The script checks its results against the published reference.

## Analysis behavior

- Linear, Logicle and GatingML Asinh scales are available independently for X and Y. Default transform parameters are T=262144, M=4.5, W=0.5, A=0; Asinh uses T/M/A. These are display defaults, not instrument calibration.
- Each saved gate retains its compensation and transform settings. Changing the displayed channels or scales does not reinterpret existing gates.
- Rectangle lower boundaries are inclusive and upper boundaries are exclusive, following FlowKit/GatingML.
- The expression/binding tool creates four quadrants within the current parent plus an overlapping **Expression+** range population. Thresholds are entered in the current axis coordinates and should come from appropriate experimental controls. Do not sum all five populations.
- Scatter displays at most 25,000 finite coordinate pairs, sampled deterministically. Gate counts, percentages, medians and histograms use the full event data. Rare populations may be visually absent from the display sample while still being counted.
- Population medians use finite values in the selected display scale. Histogram comparisons use common bin edges and normalize each nonempty sample to 100% of finite values in the selected channel.
- Source values use FlowKit's `source='raw'`, which already includes standard FCS gain/log/time preprocessing. Original event order is preserved. Prior compensation or unmixing before export is not inferred.
- Compensation can use an embedded FCS spillover matrix. Missing or incompatible matrices and detector names raise explicit errors. Custom matrix import is not implemented.
- Conflicting `SPILL`/`SPILLOVER` matrices and non-finite coefficients are unavailable. Confirm source export settings before adding compensation; see the [import review guide](docs/BD_FCS_IMPORT.md).

No automatic cell, singlet, viability or positive gates are inferred. Fluorescence, positive fractions and display/capture readouts are assay-specific; the app does not infer solution affinity, off-rate or cellular potency.

## Save and export

| Action | Result |
| --- | --- |
| Save project | JSON with named sample groups, shared gates, source-specific geometry, their transforms and compensation settings, software versions, source metadata and SHA-256 hashes. |
| Open project | Restore a strategy after reloading the source FCS files, or apply it as a template to compatible samples. |
| Export statistics | CSV with counts, percentages of total/parent, X/Y medians, transform settings, compensation, hashes and compatibility errors. |
| Export population events | Every gated event in all channels as uncompensated or compensated values. Includes source filename/hash and zero-based source-event index. Display transforms are not applied to these CSV values. |
| Export gates | GatingML 2.0 with XML-safe gate IDs and a comment mapping human names to those IDs. |
| Export plot / overlay | SVG or high-resolution PNG plus a figure record in ZIP; current axis ranges, source hashes, full-event counts and displayed event identities are retained. |
| Download analysis · ZIP | Statistics, optional full gated event CSVs, project JSON, GatingML, source hashes and settings for the current population and selected sample(s). |

**Save project does not embed the FCS events.** Keep the source files and reload them when restoring a project. Save the project JSON alongside event/statistics exports to preserve the gate definitions.

Analysis ZIPs can be exported before drawing gates. `gates.xml` is included only when saved gates exist, as recorded by `gatingml_included` in the manifest.

One browser session owns one in-memory workspace; its tabs share that workspace. Other browsers receive separate sessions. Restarting the process or expiring an idle session clears its data. Default limits are 24 samples, 100 MiB per file, 300 MiB of FCS input and 100 gates; hosted limits are configurable. RAM usage is higher than file size.

The default launcher binds to loopback. [Server mode](docs/DEPLOYMENT.md) supports remote visitors and scopes samples, gates and exports to opaque browser-session cookies. Hosted files are processed on the server; local files are processed on your computer. No remote plotting CDN is required. Organizational sign-in and durable event storage are not included.

## Compare with a human FlowJo workspace

An optional command replays an existing FlowJo workspace on its matching FCS files. It independently reads the stored FlowJo counts from XML and compares them with fresh FlowKit results, retaining full gate paths.

```sh
python -m pip install '.[validation]'
python scripts/validate_workspace.py \
  --workspace /path/to/reference.wsp \
  --fcs-dir /path/to/fcs_files
```

Outputs are written to the ignored `validation/workspace-report/` directory and are available at `/validation/` in the app after restarting it. They include a local HTML report, comparison CSV, plot and source hashes. The report exposes differences rather than tuning the gates to match saved counts.

For a public example, obtain the `data/8_color_data_set` directory from the [upstream FlowKit repository](https://github.com/whitews/flowkit), then point the command at `8_color_ICS.wsp` and its `fcs_files/` directory. Upstream example data are not included in this repository.

Saved-gate replay is distinct from automatically choosing new gates. Count agreement alone does not establish event-level agreement; that requires an independent human event-membership reference. Cross-software equivalence should be checked for the intended assay and gate types.

Add `--diagnostics` to write a local, source-hashed rectangle boundary report, including parent denominators, transforms, matrix identities and original event-index previews. Unsupported geometry/mappings are explicit; see the [diagnostic scope and public findings](docs/PUBLIC_REFERENCE_VALIDATION.md#boundary-investigation-24-november-2026).

The [frozen public-reference qualification](docs/PUBLIC_REFERENCE_VALIDATION.md) verifies source bytes, full-event preprocessing and matrix arithmetic before comparing saved FlowJo 10.6.2 counts. Its selected LSRII-labelled example passes the import checks but has exact matches at only 5 of 14 gates; exact count qualification fails. This is separate from FACSMelody/Diva export validation.

## Development

```sh
python -m pip install -e '.[dev]'
python -m pytest tests -q
node tests/test_intake.mjs
node tests/test_gating.mjs
node tests/test_plot_export.mjs
node tests/test_annotation_position.mjs
node --check aureka_flow/static/app.js
node --check aureka_flow/static/experiment.js
python examples/analyze_synthetic.py
python -m aureka_flow workflow demo --output exports/workflow-demo
```

Node.js 22 is used for the JavaScript checks; Node is not required to run the application. The numerical tests cover gate boundaries, nested percentages, transforms, compensation, full-event counting despite display sampling, polygon gates, expression/binding partitions and export round trips. Intake checks cover the file picker, whole-page drop handler, file validation and busy-state handling.

| Location | Purpose |
| --- | --- |
| `aureka_flow/engine.py` | Typed gate/project models, full-event analysis and source provenance. |
| `aureka_flow/server.py` | Local FastAPI endpoints. |
| `aureka_flow/demo.py` | Deterministic synthetic FCS data. |
| `aureka_flow/static/` | Buildless HTML/CSS/JavaScript interface and Aureka brand assets. |
| `scripts/validate_workspace.py` | Optional saved human-gate comparison. |
| `docs/README.md` | Documentation index and six-part learning path. |
| `docs/TUTORIAL.md` | Source for the user guide and yeast-display analysis walkthrough. |
| `examples/analyze_synthetic.py` | Runnable, verified analysis with an offline interactive figure. |
| `scripts/build_tutorial.py` | Rebuild the synthetic PNG/SVG figures, reference results, demo project and local guide with `pip install '.[docs]'`. |
| `tests/` | Numerical/API and upload-handler checks. |

Uploaded events, experimental workspaces, local reports, credentials and environments are excluded by `.gitignore`. Generated outputs are local files and are not sent to GitHub by the app.

## License and attribution

Aureka Flow code is distributed under the [BSD 3-Clause license](LICENSE). Aureka names and logos remain brand assets and are not covered by that software license.

The imported experiment-workflow code retains its [MIT license](aureka_flow/workflows/LICENSE). Published-data examples retain their [separate attribution and licenses](docs/workflows/papers/ATTRIBUTION.md).

FlowKit is Copyright © 2018 Scott White and is distributed under BSD 3-Clause. Its attribution and license are retained in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). See the [FlowKit paper](https://doi.org/10.3389/fimmu.2021.768541). Upstream authors do not endorse this customization.
