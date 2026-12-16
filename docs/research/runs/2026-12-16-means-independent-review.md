# 16 December 2026 — independent population-mean acceptance

## Verified state and scope

Verified exact Aureka Flow origin, clean primary cloud checkout, repository/ancestor instructions, README, current queue/research receipts, recent commits, main CI and open PRs. Accepted main `d465cae554762483e3c0e58a35ebd07270d0c4bd`, tree `47e7ed3e07d7b55ff139f67b9edf2b9793b30ee0`, has five green checks in run `49438012098`. PR #31 at `73fb657e2df62763b33123dc4e68d405310363f2` adds population-table means and finite denominators; its base predates source-label acceptance. Review uses isolated `codex/means-review-20261216`. Preserve its original author branch/worktree/index, all earlier checkouts and previews, and the primary app; no reset/force push or remote restart. No private files, metadata or credentials read/uploaded.

Integrate the pending means with accepted source labels, retaining both completion/queue entries and all nine Node suites, fifteen static scripts and nine accepted examples. Only the review worktree's documentation conflict is resolved. The on-screen median table and selected-population export retain their existing fields; new means are available in **All populations** JSON/CSV and optional analysis-ZIP `all-populations.csv`. No Prism auth/DB/module or hardware changes.

## Independent numerical finding and correction

The original magnitude-scaled NumPy mean can erase small finite residuals when large positive/negative values cancel. Running its actual helper from the PR against independent exact-float `Fraction` references gives:

| Synthetic binary64 values | Original PR mean | Reference/reviewed mean |
| --- | --- | --- |
| `[1e16, 1, -1e16, 1]` | 0.25 | 0.5 |
| `[1e308, 1, -1e308]` | 0 | 1/3 rounded to binary64 |
| `[max, max, -max, -max, 1e-300]` | 0 | 2e-301 |

Use `math.fsum` for the finite binary64 coordinates. If total/intermediate summation overflows, accumulate exact integer multiples of `2**-1074`, divide by the finite count using one final rational value, and convert the mean to float. There is no per-event Fraction list and no global rescaling that underflows a tiny residual. The ordinary path retains normal floating-point rounding; the Python docs note possible least-significant-bit double rounding on some platforms. This is not a universal correctly-rounded/vendor-equivalence claim.

The helper processes each finite value once per attempted path, with bounded auxiliary accumulator storage (integer size grows with the fixed binary64 exponent range and logarithm of the count). It is slower than a plain vectorized NumPy reduction. An illustrative **local traced** profile, excluding preallocated input arrays, measured ordinary 100k/1M values at ~0.029/0.302 s with 249 traced peak bytes, and overflow fallback 8,192/65,536 values at ~0.031/0.203 s with 1,838 traced peak bytes. These are one macOS/Python 3.11.13 run with tracing overhead, not cross-platform timing guarantees or whole-app memory claims. Exact evidence is in ignored `local-helper-profile.json`.

Preserve membership, masks, source order/hashes, per-axis finite filters, original medians/fractions and compensation/transform selection. Means remain averages of the selected axis coordinates after preprocessing and chosen compensation/transform, with X and Y denominators independent. No geometric mean, inferred MFI definition, display-sample calculation or additional compensation is introduced.

## Primary sources and decisions, accessed 2026-12-16

| Source/version/license | Decision and evidence limits |
| --- | --- |
| [FlowJo v10 statistics definitions](https://flowjo.com/docs/flowjo10/workspaces-and-samples/ws-statistics/ws-statdefinitions) and [tabular reports](https://docs.flowjo.com/flowjo/tabular-reports/), current undated official docs | Review arithmetic mean vs median and graph-space binning, plus export workflow. Explicitly label Aureka's event/coordinate computation instead of claiming numeric agreement with a binned vendor statistic. Vendor docs linked only; original code. |
| Python 3.11 [fsum](https://docs.python.org/3.11/library/math.html#math.fsum), [integer ratio](https://docs.python.org/3.11/library/stdtypes.html#float.as_integer_ratio) and [Fraction](https://docs.python.org/3.11/library/fractions.html) APIs, docs currently 3.11.18, existing PSF-licensed runtime | Use compensated summation and exact binary-input references/fallback. No Python/package upgrade, copied implementation or new service. Local runtime 3.11.13; applicable CI also covers 3.12. Preserve documented rounding limits. |
| [CPython v3.11.13 mathmodule.c](https://github.com/python/cpython/blob/v3.11.13/Modules/mathmodule.c), blob `5f5b71c4c00102649421ac808da50ae5574cd05e`, existing PSF runtime/source licensing | Inspect `math_fsum`'s intermediate-overflow error path at the installed-runtime version. Handle that failure with original integer-ratio accumulation; no source vendoring or claim that fsum alone handles every finite-result mean. |
| [NumPy 1.26 mean reference](https://numpy.org/doc/1.26/reference/generated/numpy.mean.html), existing BSD-3-Clause dependency | Review averaging/accumulator precision. Independent counterexamples justify changing this new mean helper; no array, gate, transform, reader or NumPy upgrade. |

The official [Melody/Chorus 3.0 quick guide](https://www.bdbiosciences.com/content/dam/bdb/marketing-documents/BD-FACSMelody-FACSChorus-Quick-Reference-Guide.pdf), pp.5/8, was rechecked for recorded FCS vs sort-report context. It supplies no matching vendor mean/membership fixture. HF API refreshes leave spectral-myeloid at `a8cdf4c5971fbbbb0eb8019e405ef44e6a0cbd70` and iPSC-CM/cTnT at `b4717abe28ecf9e2b82b02028bd9f2ed369b3243`, both declared CC-BY-4.0 and unchanged. Keep their prior defer decisions; no raw dataset/model, paid/gated service or access requirement adopted. Previous assay-method/standards investigations remain prior evidence, not a new vendor or biological validation.

## Validation

- **568 Python tests / 351 subtests** pass. Twenty mean cases include the original eleven plus nine review cases: exact-float rational references, positive/negative overflow/cancellation/subnormal cases, event permutations, a real generated 65,536-event float32 FCS above a 100-point display sample, and HTTP/CSV/ZIP cancellation output. Against the original PR helper, the nine new cases yield **8 failed / 1 passed**. Function substitution runs in a separate process; runtime files are not modified for before-fix tests.
- New `examples/verify_population_means.py` independently checks 65,536 generated events, original source-order child mask, source hash, root X mean **0.5**, finite X/Y **65,536/65,534**, and a **98-event** child with exact-float-reference means. Controlled binary64 extreme checks are labeled separately from generated FCS. The example can create a fresh synthetic file and independently inspect real browser CSV/analysis ZIP downloads; no private input required. CI runs it on every platform.
- Nine Node suites, fifteen JS syntax checks, all ten examples, workflow demo and dependency check pass. Static assets remain identical to accepted source-label main. No new statistic is displayed in the existing median-only screen table.
- Fresh Chrome upload/gating/All populations CSV and analysis-ZIP downloads pass independent byte/table checks, including means, finite counts, SHA-256, coordinate labels, unchanged project/gates and second-session isolation. Selected-population CSV retains its old columns. An initial harness export used Logicle automatically selected after a channel change, and correctly differed from a linear reference; the accepted run explicitly chooses Linear after choosing X. This required no product change and reinforces the exported-coordinate distinction.
- Fresh frozen public LSRII/FlowJo 10.6.2 replay: all five byte/order/preprocessing/compensation/native/hash checks and nine literal rectangles pass; only **5/14** stored counts are exact, maximum difference **690**. Qualification remains false/exit **1**, with no gate/tolerance tuning. This is a count check, not a vendor mean comparison or authentic Melody/Chorus qualification.

Ignored artifacts are under `exports/means-review-20261216/`. Durable dated receipt and PR contain the tested final head/tree, hosted Windows/macOS/Linux/Docker jobs and merge-tree identity. Stop only the owned review server; preserve user previews. No remote deployment or private Diva comparison performed.

## Remaining queue

Continue reviewed reusable analytical report templates/multi-panel iteration with explicit per-panel source/group compatibility. Any on-screen mean selector must preserve coordinate/finite-denominator clarity; it is separate from this export addition. Obtain permitted authentic Melody/Chorus FCS tied to exact software/export/matrix settings and independent vendor counts/memberships; keep private Diva validation and public FlowJo lineage discrepancies separate. Fluorescence summaries do not establish solution affinity or cellular function.
