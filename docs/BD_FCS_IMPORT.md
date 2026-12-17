# Review BD FCS imports

Start with FCS files exported by the acquisition software. Aureka Flow currently provides file-based analysis; instrument control, live acquisition, proprietary experiment databases and automatic import of FACSChorus gates are not implemented.

FACSDiva experiment XML has a separate [preservation and reviewed gate-reconstruction workflow](BD_XML_IMPORT.md). It keeps the complete original export and can apply explicit, per-sample XML compensation; it does not imply support for the FACSChorus XML format.

You can now upload an ordinary `.zip` containing FCS files directly. Nested folders and Unicode member names are preserved in provenance. Only FCS samples are read; accompanying reports, macOS resource-fork files and nested archives are skipped, with a count shown after import. Keep the original archive: saved projects retain its name and SHA-256, each member's path/CRC32, and the SHA-256 of the actual FCS bytes, rather than embedding the archive.

Identical FCS bytes reuse one sample while retaining distinct archive memberships. Same-named members in different folders remain distinct when their bytes differ. The app reads selected members in memory and does not extract them to disk. Archive structure/limit errors reject that archive before importing its samples. Individual FCS read/parse errors identify the affected member; other valid samples can still load. Review the ready count and any errors before analysis.

ZIP intake supports stored/Deflate compression and complete, single-volume archives. Encrypted FCS members, links/special files, unsafe or duplicate member paths and ZIP64 directories are unsupported. Defaults are 100 MB per uploaded archive and expanded FCS member, 300 MB of expanded FCS per request, 24 FCS members per archive, and 256 total entries / 2 MB of central-directory metadata. Existing workspace/global input budgets also apply. Each sample can retain up to 24 distinct archive memberships. These are bounded file-import rules, not a live or watched-folder connection.

After uploading, the import review below the sample name shows the source-reported cytometer (`$CYT`), file creator (`CREATOR`, when supplied) and embedded-matrix status. **View source details** contains the acquisition date, clock fields and timestep, exact channel labels, one-based parameter numbers, matrix details and original metadata. File creator can name export software; it is not an independently verified acquisition-software version. Missing fields stay unknown. Saved projects and analysis ZIPs retain the review and source SHA-256.

Use the detector (`$PnN`) to identify a channel and the stain (`$PnS`) as its optional label. Two channels can have the same stain label. Aureka preserves detector identity and parameter order; it does not assign expression/binding roles from dye names or rename detectors to guess compatibility.

Browser uploads and native batch analysis now preserve literal primary-TEXT values: dollar characters in detector/stain names, escaped separators, UTF-8 labels and value whitespace. Legacy Latin-1 is a compatibility fallback. For example, `FITC$-A` and `FITC-A` remain two distinct detectors, with the original parameter/event order. Repeated keywords (including case variants) are rejected before loading, rather than silently choosing a value. Primary TEXT is limited to 16 MiB and 4,096 parameters. DATA offsets, decoding and supported formats still use the pinned reader's strict checks.

If an older project was saved with a detector name that lost a dollar character or retained an escaped separator, review/recreate the affected gate using the original FCS detector identity. No alias is guessed. These changes cover Aureka's browser/native import paths; optional external FlowJo workspace replay still needs its own matched-file validation. The original FCS bytes are never rewritten.

Browser and native analysis require decoded DATA values to match `$TOT × $PAR` before constructing a sample. A mismatch or incomplete event row stops that file with declared events/parameters and decoded values in an `FCS DATA` diagnostic. Re-export a complete file; no truncation, padding or metadata repair is guessed. Multi-file/ZIP uploads keep valid samples and identify rejected files. Native batches fail before creating result outputs, including when an earlier file was valid. HEADER/TEXT-only inspection remains a report of declarations, not event validation.

Browser and native event loading also validate the numeric settings used for preprocessing. Applied non-Time `$PnG` gains and `$TIMESTEP` on a recognized Time channel must be finite and positive; supplied `$PnE` must contain exactly two finite, nonnegative values. A rejected file reports `FCS preprocessing` and the affected keyword, with a review/re-export instruction. Invalid metadata is not repaired. Valid members of a mixed ZIP can still load. HEADER/TEXT-only inspection continues to report declarations without qualifying event preprocessing.

Absent keywords keep the pinned reader's defaults. A single recognized Time parameter keeps the pinned reader's numeric gain exception. Multiple case-insensitive Time parameters (for example `Time` and `time`) are rejected as ambiguous; none is silently selected or renamed. `$TIMESTEP` is unused when there is no recognized Time channel. The existing legacy logarithmic `$PnE=f1,0` offset behavior is retained. Non-finite DATA measurements remain separate from invalid metadata: they retain their event positions and existing finite-count/QC treatment. This is numeric preprocessing validation, not a complete FCS conformance check; see the [13 December reference cases](research/runs/2026-12-13-preprocessing-metadata.md).

The [28 November compatibility record](research/runs/2026-11-28.md) documents 17 independent synthetic import cases, including gain/Time and spillover equations, plus the separate frozen public reference. These checks do not establish FACSMelody/FACSChorus export compatibility or vendor gate-count agreement.

For native HEADER/TEXT inspection and native analysis, finish exporting before opening a file. If its file identity, size or modification/change timestamps differ between the initial metadata read and the completed SHA-256 pass, Aureka rejects the inspection with `input changed during inspection; result discarded`. Retry after the export is complete. This prevents detected changes from pairing earlier detector settings with a later file hash. Native analysis also retains its final source-hash check.

This is best-effort filesystem change detection, not an atomic snapshot or a watched export folder. Timestamp precision and file identifiers depend on the filesystem; changes that leave all observed attributes unchanged can escape detection. Browser intake already parses its uploaded byte buffer and is unaffected. The [11 December record](research/runs/2026-12-11-fcs-inspection-stability.md) distinguishes synthetic replacement tests from the separate public reference and unverified hardware compatibility.

**Source values** means no additional compensation by Aureka. These values include FlowKit's standard FCS gain/log/time preprocessing. They may already reflect processing performed before export. The presence or absence of an embedded matrix cannot by itself establish that history.

**Embedded FCS spillover** applies the usable embedded matrix to the source values. Confirm the acquisition/export settings first to avoid applying compensation twice. Conflicting `SPILL` and `SPILLOVER` matrices, non-finite coefficients and matrices that cannot be parsed/applied are unavailable, with an explicit error. Equivalent numeric representations of the same matrix are accepted. Source-value analysis remains available; choosing the unavailable matrix does not silently fall back to another mode.

An analysis ZIP can be downloaded before drawing gates. It retains source review, statistics and optional source events. `gates.xml` is included only when saved gates exist; `manifest.json` records `gatingml_included`. Direct GatingML export requires a saved population.

## Batch processing

The native `aureka-flow-workflow core analyze` and `run` paths use the same embedded-matrix checks as the browser. With `compensation.state` set to `embedded`, conflicting `SPILL`/`SPILLOVER`, non-finite coefficients, and malformed or unusable matrices stop analysis before output is created. Equivalent numeric representations of the same matrix remain acceptable.

For reproducibility, native measurements retain a SHA-256 for every accepted embedded-matrix keyword in `processing.embedded_matrix_keyword_sha256`. The existing `embedded_spillover_sha256` field still identifies the preferred keyword (SPILLOVER, otherwise SPILL). `source_compensation_state` remains `unverified` in every native mode. The config's `uncompensated` and `already_compensated` states are user declarations: they read source values with no additional compensation and do not require a usable embedded matrix.

## Evidence and remaining validation

The [BD FACSMelody user guide](https://www.bdbiosciences.com/content/dam/bdb/marketing-documents/FACSMelody-ug-ruo.pdf) (23-18120-03, March 2020, page 61) describes recording FCS data and exporting via Data Sources. The [quick reference](https://www.bdbiosciences.com/content/dam/bdb/marketing-documents/BD-FACSMelody-FACSChorus-Quick-Reference-Guide.pdf) covers FACSChorus 3.0. These documents establish an export route, not validation of this application's compatibility with every BD software version.

The public automated fixtures have synthetic events and BD-like metadata. A private FACSDiva 8.0.1/LSRFortessa export has now been checked locally through the XML adapter; details and limits are in the XML guide. No authentic FACSMelody/FACSChorus validation is claimed. Matched vendor population statistics and verified channel identities remain necessary for cross-software comparison; internal membership/round-trip agreement does not establish vendor equivalence.


### Record the product family and export matrix

Record the cytometer model, software/export version and the matrix selected at export. The [FACSChorus 5.4 product notice](https://www.bdbiosciences.com/content/dam/bdb/marketing-documents/support/FACSChorus-Product-Notice.pdf) (NPM-4656 v1.0, August 2024) describes a choice of exported matrix. For **FACSDiscover A8/S8**, the [data-management job aid](https://www.bdbiosciences.com/content/dam/bdb/marketing-documents/discover-learn/training/data-management-job-aid.pdf) (NPM-6380 v2.0, November 2025) says FCS data/statistics depend on the recording-specific or latest unmixing matrix selected at export. That evidence concerns the named spectral product family; it does not validate FACSMelody exports. A shared FACSChorus software name cannot establish identical export behavior across instruments, and an embedded matrix alone cannot prove whether source values need further compensation.


### 9 December 2026 evidence refresh

The [layout acceptance](research/runs/2026-12-09-layout-review.md) uses 90,000 deterministic synthetic events, preserving source hashes, original displayed indices, effective gates and full-event statistics in per-panel records. It does not validate FACSMelody/FACSChorus exports. A fresh run of the frozen public LSRII/FlowJo 10.6.2 reference still passes byte/order/gain-Time/matrix/native/hash checks but matches only **5/14** stored gate counts (maximum difference **690**); the nine rectangle arithmetic diagnostics have zero membership mismatches. Exact vendor count qualification remains false. A permitted authentic Melody/Chorus FCS, named software/export version, matrix/history settings and matched independent statistics or memberships are still required; the separate private Diva comparison remains open. No live instrument or private-file upload was introduced.


### 10 December 2026 plotting scope

[Optional callout arrows](research/runs/2026-12-10-callout-arrows.md) retain the source, effective gates, full-event statistics and original display identities; independent checks use only 90,000 seeded synthetic events. This formatting-only change adds no compensation or gate calculation and does not qualify BD exports. The 9 December frozen LSRII/FlowJo 10.6.2 result above remains the latest reproduced public count check (5/14 exact, maximum difference 690); it was not rerun or tuned for arrows. Authentic permitted FACSMelody/FACSChorus data tied to a named export/software version, compensation history and independent vendor statistics/memberships are still missing. Keep private Diva validation separate.


### 11 December 2026 annotation scope

The [multi-annotation review](research/runs/2026-12-11-multiple-annotations.md) checks seeded synthetic scatter/histogram/overlay exports against original event indices, source hashes, effective gates and full-event statistics. Annotation settings add no analytical gate or compensation pass. The last reproduced public LSRII/FlowJo 10.6.2 count qualification remains the separate 9 December result (5/14 exact, maximum difference 690); this presentation change did not rerun or resolve it. Authentic version-linked FACSMelody/FACSChorus exports, compensation/export settings and matched independent vendor statistics/memberships remain necessary. No new private-data or hardware validation is claimed.

### 12 December 2026 integration scope

The [FCS stability integration](research/runs/2026-12-12-inspection-main-integration.md) retains the accepted multi-annotation interface and repeats the frozen public reference on the combined source: all five import checks and nine literal rectangle checks pass; stored FlowJo counts remain 5/14 exact with maximum difference 690, so qualification remains false. This supersedes the earlier dates above for the latest reproduced check, without establishing vendor memberships or authentic FACSMelody/FACSChorus export compatibility.


### 12 December 2026 independent native-source review

The [independent integration](research/runs/2026-12-12-stability-review.md) reproduces gain/settings from one synthetic file being paired with a replacement's hash and events, then verifies rejection and preservation of new/existing CLI result paths on failure. Run `PYTHONPATH=. python examples/verify_fcs_source_stability.py` for a temporary-file demonstration; stable gain-2 signals retain median 10 and original event range `[0,3)`. File identity/size/integer modification/change timestamps provide best-effort detection, not a lock, atomic snapshot or universal export-completion signal; finish acquisition/export before analysis. The final native SHA-256 check remains.

A fresh frozen public LSRII/FlowJo 10.6.2 run still passes all five import/processing/native/hash checks and nine literal rectangle diagnostics but only **5/14** stored gate counts match (maximum difference **690**); qualification remains false. No authentic version/settings-linked FACSMelody/FACSChorus fixture or independent vendor counts/memberships was obtained. Separate private Diva needs and instrument families remain explicit; this fix adds no live interface.


### 13 December 2026 histogram-batch scope

The [reviewed histogram batch](research/runs/2026-12-13-histogram-batch.md) preserves source hashes, effective gates, full-event population/finite denominators and exact shared edges; incompatible sources block the complete batch. Independent arithmetic and actual SVG/PNG checks use seeded synthetic files only. Recorded FCS population counts remain distinct from acquisition/selection and sort counters; no report counters were imported. The latest reproduced frozen LSRII/FlowJo result remains the 12 December 5/14 exact result, maximum difference 690; it was not rerun or resolved for this plotting change. Authentic permitted FACSMelody/FACSChorus FCS, named export/software version, matrix/history settings and matched independent statistics/memberships are still needed. No private-file or live instrument validation was added.

### 14 December 2026 preprocessing/batch integration

The [integrated source check](research/runs/2026-12-14-preprocessing-batch-integration.md) retains accepted batch figures alongside the pending preprocessing guard and repeats the frozen public reference. All five import/processing/native/hash checks and nine literal rectangle checks pass; stored FlowJo counts remain 5/14 exact, maximum difference 690, with failed qualification. This is the latest reproduced check, superseding earlier dates above; it does not supply authentic Melody/Chorus version validation or independent vendor memberships.


### 14 December 2026 independent preprocessing review

The [independent review](research/runs/2026-12-14-preprocessing-independent-review.md) closes a Time-alias loophole in the numeric metadata guard and checks rejected imports against existing session/gate and CLI output preservation. Run `PYTHONPATH=. python examples/verify_fcs_preprocessing.py` for a temporary, synthetic, independently written byte/arithmetic reference. Valid gain/Time conversion, negative/nonfinite DATA, full-event masks and original indices/hashes are retained. Fresh browser uploads and accepted batch SVG/PNG exports pass synthetic checks. The frozen public reference again passes all five import checks and nine literal rectangle diagnostics but remains **5/14** stored counts exact, maximum difference **690**, qualification false. Authentic version/export/matrix-linked Melody/Chorus files and independent vendor counts/masks are still missing; this is not a hardware qualification or a private Diva count comparison.


### 15 December 2026 source-label plotting scope

The [source-label fix](research/runs/2026-12-15-source-labels.md) keeps exact detector identity separate from source-reported stain text. Mixed/blank labels receive explicit overlay/review treatment; individual batch axes retain their own source label. Synthetic byte/membership/figure checks do not qualify authentic BD exports or establish biological equivalence of matching detector/label strings. Gate, compensation and denominator arithmetic is unchanged. The latest public FlowJo replay remains the 14 December 5/14 exact result (maximum difference 690), not rerun for labeling. Authentic permitted Melody/Chorus FCS, exact software/export/matrix history and independent vendor counts/masks are still needed. No private or live instrument data were used.


### 16 December 2026 mean-export scope

The [population-mean review](research/runs/2026-12-16-means-independent-review.md) validates arithmetic means in selected-axis coordinates with explicit per-axis finite denominators and improved cancellation/overflow behavior. Generated FCS and controlled binary64 numeric cases are synthetic. Source preprocessing, compensation state, gate memberships and original indices/hashes are preserved. A fresh frozen LSRII/FlowJo count check still passes all five import checks and nine rectangle diagnostics but remains 5/14 exact, maximum difference 690, qualification false. This supplies no vendor mean or authentic Melody/Chorus equivalence; permitted version/export/matrix-linked files and independent vendor counts/masks remain needed. Sort counters are not intensity or population denominators. No private files or live hardware were used.

### 16 December 2026 public Melody-labelled import reference

A permitted public file is now available as a narrow import reference: Wang and Simmel's [Zenodo 5174952](https://zenodo.org/records/5174952), CC BY 4.0. Its own keywords report FACSMelody / BD FACSChorus **1.1.19.0**; this software build has not been independently confirmed against an official version-specific export manual. The [pinned manifest](research/fixtures/zenodo-5174952.json) and `examples/verify_melody_reference.py` retain exact checksums, 5,000 events and 22 parameters. Independent float32 DATA decoding plus Time preprocessing agrees exactly with imported source-coordinate values and order; detector/stain identities, full-event means and finite denominators, limited display and source hashes agree. This supersedes the prior lack of any permitted Melody-labelled fixture, without establishing instrument-wide compatibility.

The file's eight-channel identity spillover matrix excludes width and auxiliary parameters. The current pinned reader marks it unusable because its fluorescence-channel selection includes additional parameters; requesting FCS compensation is explicitly rejected. Source-coordinate analysis remains available. Export compensation history is unknown; no automatic matrix repair or extra compensation was applied. Resolving this subset-channel handling with independently checked matrices is the next interoperability priority. No matched FlowJo workspace or vendor memberships were obtained.

The [16 December integration](research/runs/2026-12-16-means-source-labels-integration.md) also repeats the separate frozen LSRII/FlowJo 10.6.2 reference: all five import checks and nine literal rectangle checks pass, but only **5/14** stored counts match, maximum difference **690**, qualification false. These are separate instruments and evidence sets.

### 17 December 2026 explicit spillover detector subsets

A square embedded `SPILLOVER`/`SPILL` matrix may now name an exact subset of eligible PnN detectors. Only those named columns receive the added compensation, in matrix order; unlisted width/auxiliary and Time columns remain unchanged after standard FCS preprocessing. Omitted parameters are not reclassified as null channels. Unknown, duplicate, case/stain-aliased, non-finite, singular, malformed and conflicting contracts remain unusable. Import/project review and embedded native outputs list the included detectors and excluded parameters; original strings/hashes remain.

The same reviewed matrix drives display, full-event gates and source-specific GatingML (`Aureka_FCS`), with standalone replay checks. The public Melody-labelled identity-subset file now passes explicit compensation; the earlier rejection above is superseded for that exact file. Nonidentity arithmetic is separately synthetic. Source compensation history and the reported Chorus build remain unverified: confirm export settings before choosing **Embedded FCS spillover**. No automatic additional compensation, vendor-count agreement, spectral unmixing or live hardware support is implied. See the [17 December evidence](research/runs/2026-12-17-compensation-subsets.md).

For a reproducible demonstration, run `PYTHONPATH=. python examples/verify_compensation_subsets.py --write-demo /new/directory`. Upload the generated file, select Signal-A and Linear, choose Embedded FCS spillover, switch to histogram and save a gate named Selected with bounds [0,4). Expected full-event count: 15,420 of 65,536. Download its project/GatingML or use All populations CSV/analysis ZIP; plot sampling is independent of these counts. The example is synthetic and does not use private inputs.

### 17 December 2026 independent review and multi-source exports

The [subset review](research/runs/2026-12-17-subset-compensation-review.md) supersedes the prior eight-channel-matrix rejection: the permitted public Melody-labelled file now imports its explicit detector subset and reproduces identity compensation across all 5,000 events/22 parameters. Omitted measurements retain their preprocessed source values; none are guessed to be null. Source-reported FACSChorus 1.1.19.0, export/compensation history and hardware-wide compatibility remain unverified. Synthetic nonidentity tests independently check literal detector order, gain/Time handling, omitted nonfinite values, full-event gates and source hashes. Invalid/conflicting matrices remain unavailable.

Analysis ZIPs with multiple samples and FCS-compensated gates contain a source-specific GatingML file for every selected source, each bound by SHA-256 in the manifest. Select the matching file before replay; one sample's explicit matrix must not be reused for another sample. Single-source downloads retain `gates.xml`. This is file-based analysis, with no live instrument integration or automatic matrix repair. The fresh separate LSRII/FlowJo comparison remains 5/14 counts exact (maximum difference 690), qualification false.
