# 16 December 2026 — population means, source labels and a public Melody reference

## Resume and reconcile

Resumed the isolated `codex/finite-population-means` worktree from the complete 15 December receipt, local/provider head `73fb657e2df62763b33123dc4e68d405310363f2`, tree `feb13cafb7a950ef75112c619d32298a24029533`. Verified `origin` against `Drjackxiaoyuchen/aureka-flow`, the repository instructions, README, FlowJo review, current development queue and recent ledgers. The cloud checkout was not read or modified; the primary app checkout was preserved.

GitHub [PR #31](https://github.com/Drjackxiaoyuchen/aureka-flow/pull/31) had become conflicting after accepted [PR #32](https://github.com/Drjackxiaoyuchen/aureka-flow/pull/32) advanced main to `d465cae554762483e3c0e58a35ebd07270d0c4bd`, tree `47e7ed3e07d7b55ff139f67b9edf2b9793b30ee0`. Recovered that exact signed main commit and merged it into the existing development branch. Only `docs/DAILY_DEVELOPMENT.md` conflicted; retained both completed records and the current queue. Backup `codex/means-before-labels-20261216` retains the pre-integration head.

The population-mean engine and its numerical/API tests are byte-identical to the tested PR head. Every UI/static file, current CI workflow and source-label/batch reference/test remains byte-identical to accepted main. The existing source-specific histogram labels and full-event mean exports therefore coexist without a new UI or calculation implementation. No deployment or main-branch merge was performed. Publication/tested-tree identities and hosted CI results belong in the dated external receipt, avoiding a self-referential commit identity here.

## Fresh integrated validation

- **559 Python tests passed, 351 subtests**, with the existing Starlette TestClient deprecation warning.
- Derived the checks from the current CI: **9 Node suites, 13 JavaScript syntax checks, 9 reference examples**, workflow demo and dependency check; **33 commands passed**. The optional public-data example below is an additional check, separate from those nine synthetic examples.
- Fresh frozen public LSRII/FlowJo 10.6.2 reference: all five import/processing/native/hash checks and nine literal rectangle diagnostics pass; only **5/14** stored FlowJo counts match, maximum absolute difference **690**. Qualification remains false; expected exit status 1 was recorded, not bypassed. Counts do not establish event-level agreement.
- No fresh browser interaction was required for this integration: the complete UI is identical to accepted main. Actual browser/figure acceptance remains the separately recorded [source-label review](2026-12-15-source-labels.md), not a newly reproduced claim.

Local ignored evidence is under `exports/means-labels-integration-20261216/`: test/command logs, code hashes, public-reference reports, raw source metadata and publication records. A source-code hash check binds each public-data result to the integrated engine/import implementation.

## Newly verified public Melody-labelled file

The new repository scout below led to Wang and Simmel's [Zenodo record 5174952](https://zenodo.org/records/5174952), published 10 August 2021, DOI `10.5281/zenodo.5174952`. Independently read its original API record: open access, **CC BY 4.0**, file `210324_PBS1.fcs`, **446,030 bytes**, record MD5 `1b2d202d65519a461a8f9bbafeb4c8e2`. Downloaded that file separately, verified the MD5 and SHA-256 `151400b760cc854284db98313e3ad6ba38f2fa961d928fac9f947f0f37743f48`, and retained it outside Git. The [manifest](../fixtures/zenodo-5174952.json) supplies attribution, license, source and immutable content identity. No binary is redistributed here.

The file's own TEXT reports `FACSMelody`, `BD FACSChorus 1.1.19.0`, acquisition date `27-MAR-2021`, FCS 3.1, 5,000 events and 22 parameters. This is source-reported provenance, not official confirmation of that software build or the export/matrix history. It replaces the previous absence of a permitted Melody-labelled fixture; it does not establish instrument-wide compatibility.

Run from the repository root after separately obtaining the pinned file:

```sh
PYTHONPATH=. python examples/verify_melody_reference.py /path/210324_PBS1.fcs
```

The read-only example performs no download or input modification. Its independent little-endian float32 DATA decoding and explicit Time × 0.01 conversion agree exactly with every imported value in original event order. Literal detector/stain/parameter mappings, native declared count/hash, full-event arithmetic means/medians and finite denominators pass; a 100-point display remains separate from 5,000-event analysis. For untransformed `GFP*-A` and `FSC-A` without additional compensation, means are respectively `0.7556668724179268` and `83.16705546071528`; each finite denominator is 5,000. Source hashes and unchanged gate revision are checked. Separate truncated and same-size altered inputs are rejected before analysis. These are import/statistics checks, not biological conclusions or vendor gate agreement.

**Concrete remaining interoperability limitation:** the file has an eight-channel identity spillover matrix, omitting width and auxiliary parameters. The pinned reader's fluorescence selection includes those extra parameters, so embedded compensation is marked unusable and an explicit compensation request is rejected. Source-coordinate analysis succeeds. No labels were guessed, parameters reclassified or matrix repaired in this run. The example records this outcome; if explicit subset support is added later it checks the identity result independently instead of requiring permanent rejection. Source compensation history is unverified, and no matching FlowJo workspace, vendor counts or event memberships are available.

## Source scout and adoption decisions

Access date for the following sources: **16 December 2026**.

- **New candidate:** [CytoWeave](https://github.com/robert-mcdermott/cytoweave/tree/19d47bb9bfc3436836dcda56212a396f7d5c3ca4), exact commit `19d47bb9bfc3436836dcda56212a396f7d5c3ca4`. Inspected README, Apache-2.0 license (blob `6868d6db7bc6b628e345ef42853d1712776ded62`), validation methods/fetch code and [source manifest](https://github.com/robert-mcdermott/cytoweave/blob/19d47bb9bfc3436836dcda56212a396f7d5c3ca4/validation/sources.json) (blob `5e417599339a66a3acaf95ff3231fbabbda9799e`). Its documentation claims broad reader/workspace coverage and reference comparisons, including FCS 3.2 and FACSDiscover/FACSChorus acquisition gates. These are upstream evaluations, not locally reproduced results. Its manifest identifies the Melody-labelled Zenodo file; checked the original record, permission and bytes independently before use. Adopt **only that fixture lead**, with separate dataset attribution. No candidate code, package, models, other datasets or claimed capabilities were adopted. A source manifest's license assertion alone was not accepted as permission.
- **Official FlowJo:** [v10 Sample Properties](https://www.flowjo.com/docs/flowjo10/workspaces-and-samples/samples-and-file-types/ws-sampleinfo). Per-sample metadata/parameter/compensation review remains a useful functional reference. Labels do not prove common reagents or acquisition settings. No proprietary implementation or assets were copied.
- **Official BD:** [FACSChorus 5.4 product notice](https://www.bdbiosciences.com/content/dam/bdb/marketing-documents/support/FACSChorus-Product-Notice.pdf), NPM-4656 v1.0, 0824. Its matrix-selection/export discussion supports keeping export compensation history explicit. It does **not** confirm the much older 1.1.19.0 source-reported build or supply a live instrument interface.
- **ISAC:** attempted the [FCS 3.1 normative copy](https://www.citometriagic.it/wp-content/uploads/2025/02/FCS_3_1.pdf); access failed this run. Distinct detector/stain semantics retain the prior inspected evidence in the accepted source-label record, not a new normative-reading claim.
- **Hugging Face:** bounded `FACSChorus` catalogue searches returned zero models, datasets and Spaces; no card/model adoption or absence-of-all-data claim follows. FlowRepository/official-version searches produced no additional selected fixture. The related Wang/Simmel [paper](https://doi.org/10.1093/nar/gkac275) was located; the publisher PDF opened but subsequent targeted method lookups failed, so its methods were not used to validate the file's export version or vendor analysis. No machine-learning or biological-performance claim was imported.

## Next priority

Review PR #31 on its exact integrated head. Then use this permitted Melody-labelled file to reproduce and address **explicit spillover detector subsets versus auxiliary/width parameters**, with independent nonidentity matrix arithmetic, no silent double compensation and preserved event indices/source identities. Obtain official version-specific export documentation and matched vendor statistics/memberships before widening compatibility claims. Reusable analytical report templates remain the next plotting workflow priority; separate private Diva validation and the frozen LSRII FlowJo mismatch remain unresolved.
