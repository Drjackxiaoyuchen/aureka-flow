# Population statistics and arithmetic means

Use the existing **All populations** table and its CSV download to compare all saved populations across the selected samples. The JSON endpoint `/api/population-table`, its CSV export and the optional `all-populations.csv` in an analysis ZIP now include arithmetic means and their explicit finite-value denominators. The on-screen table continues to show its existing median columns. The separate selected-population comparison CSV retains its existing fields.

| Added field | Meaning |
| --- | --- |
| `mean_x`, `mean_y` | Arithmetic mean of all finite values on that population's selected axis. Empty/no-finite axes return JSON `null` / an empty CSV cell. |
| `finite_x`, `finite_y` | Number of finite values actually used on each axis, including for the existing median. |
| `intensity_statistics_space` | `selected_axis_coordinates`: standard FCS preprocessing, selected compensation, then the selected per-axis transform. Review the existing channel, compensation and transform columns alongside each statistic. |

The new CSV fields follow the existing columns. Missing Y is explicit: `y_channel` is absent/null, `mean_y` is null and `finite_y` is zero. A failed/incompatible sample keeps its error row without invented numeric summaries.

For a population with X values `[0, 2, 10, 30]`, the arithmetic mean is 10.5 and median is 6. If the zero is non-finite instead, its population count is still four, its finite X denominator is three, and its mean is 14. Y uses its own finite values; an event with invalid Y can still contribute finite X. Negative and zero measurements are retained. Empty gates return no mean rather than a fabricated zero.

Means are calculated from **all selected events**, independently of plot downsampling, histogram bins or display limits. Population membership, original event order, counts and parent/total fractions are unchanged. The mean's denominator is its per-axis finite count; a parent fraction still uses the parent population count. Source hashes and existing sample/gate-path/override identifiers remain in the table. Keep the original FCS and saved project for membership replay; the analysis ZIP also retains the project and applicable GatingML definitions.

For nonlinear coordinates, `mean(transform(values))` generally differs from `transform(mean(values))`. These columns use the former. Select linear axes when you need the mean in source/compensated measurement coordinates. Source-value mode still includes the pinned reader's standard FCS gain/log/Time preprocessing; compensation history before export remains unverified. This does not add a geometric mean or define the ambiguous abbreviation MFI for an assay.

Means use compensated binary64 summation to preserve small residuals when positive/negative values cancel. If summation overflows, an exact integer accumulator of the binary64 values and one final rational division preserve a finite mean, including tiny cancellation residuals. Auxiliary accumulation memory is bounded; no per-event rational list or new dependency is added. This is slower than a plain vectorized reduction. Normal floating-point rounding still applies on the ordinary path; existing median calculations retain their behavior. See the [independent review](research/runs/2026-12-16-means-independent-review.md) for numerical and local performance limits.

These are original Aureka calculations on event values, not a replay of FlowJo's graph-space binning/statistics implementation. They do not establish cross-software numeric equivalence, binding affinity or cellular function. See the [15 December evidence](research/runs/2026-12-15-population-means.md) for API/CSV/ZIP, full-event, transform and compensation references.


Run `PYTHONPATH=. python examples/verify_population_means.py` for a 65,536-event synthetic reference. `--write-demo /new/directory` creates generated FCS only. Upload it, draw an X histogram range on channel **Y**, named **Child**, from 0 inclusive to 100 exclusive. Then choose scatter, select channels **X** and **Y** and explicitly select **Linear after each channel selection**. In Compare samples choose All events and Table scope → All populations, then download the CSV or analysis ZIP. Verify with `--download /path/to/file.csv` or `--download /path/to/analysis.zip`. Expected root mean X is 0.5, finite X/Y are 65,536/65,534 and Child count is 98. The demo and controlled extreme float64 cases are synthetic; no vendor-equivalent intensity or assay function is inferred.
