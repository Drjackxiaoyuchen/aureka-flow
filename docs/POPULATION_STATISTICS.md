# Population statistics and arithmetic means

Use the existing **All populations** table and its CSV download to compare all saved populations across the selected samples. The JSON endpoint `/api/population-table`, its CSV export and the optional `all-populations.csv` in an analysis ZIP now include arithmetic means and their explicit finite-value denominators. The on-screen table continues to show its existing median columns. The separate selected-population comparison CSV retains its existing fields.

| Added field | Meaning |
| --- | --- |
| `mean_x`, `mean_y` | Arithmetic mean of all finite values on that population's selected axis. Empty/no-finite axes return JSON `null` / an empty CSV cell. |
| `finite_x`, `finite_y` | Number of finite values actually used on each axis, including for the existing median. |
| `intensity_statistics_space` | `selected_axis_coordinates`: standard FCS preprocessing, selected compensation, then the selected per-axis transform. Review the existing channel, compensation and transform columns alongside each statistic. |

The new CSV fields follow the existing columns. Missing Y is explicit: `y_channel` is absent/null, `mean_y` is null and `finite_y` is zero. A failed/incompatible sample keeps its error row without invented numeric summaries.

For a population with X values `[0, 2, 10, 30]`, the arithmetic mean is 10.5 and median is 6. If the zero is non-finite instead, its population count is still four, its finite X denominator is three, and its mean is 14. Y uses its own finite values; an event with invalid Y can still contribute finite X. Negative and zero measurements are retained. Empty gates return no mean rather than a fabricated zero.

Means are calculated from **all selected events**, independently of plot downsampling, histogram bins or display limits. Population membership, original event order, counts and parent/total fractions are unchanged. The mean's denominator is its per-axis finite count; a parent fraction still uses the parent population count. Source hashes, effective gates and existing sample identity fields remain in the table/export records.

For nonlinear coordinates, `mean(transform(values))` generally differs from `transform(mean(values))`. These columns use the former. Select linear axes when you need the mean in source/compensated measurement coordinates. Source-value mode still includes the pinned reader's standard FCS gain/log/Time preprocessing; compensation history before export remains unverified. This does not add a geometric mean or define the ambiguous abbreviation MFI for an assay.

Floating-point means use magnitude scaling before accumulation to avoid overflowing a finite result when summing very large finite values. Tests cover cancellation, zeros and equal subnormal values. Normal floating-point rounding still applies; existing median calculations retain their behavior.

These are original Aureka calculations on event values, not a replay of FlowJo's graph-space binning/statistics implementation. They do not establish cross-software numeric equivalence, binding affinity or cellular function. See the [15 December evidence](research/runs/2026-12-15-population-means.md) for API/CSV/ZIP, full-event, transform and compensation references.
