# harmonized-omics-evaluation-records

## OmicsCV Pairs

**OmicsCV Pairs** covers 1,102 public omics tasks. The 1,087 tasks that completed evaluation with the original labels yielded 1,512,300 pairs of test predictions. Each pair links the pre-split and fold-contained predictions for the same test observation, method, repeat and outer fold.

This repository contains the evaluation and validation code for the five supervised feature construction methods.

The [v1.0.6 evaluation code](https://github.com/23008613g/harmonized-omics-evaluation-records/tree/v1.0.6) and the current branch use the same evaluation logic. This branch also provides a [data assembly script](scripts/restore_omicscv.py) for combining the two data records locally.

- Data record (reserved DOI) https://doi.org/10.5281/zenodo.24071269
- The author's contributions to the derived records are licensed under CC BY 4.0. Third-party material retains its original terms. The [MicrobiomeHD source data](https://doi.org/10.5281/zenodo.569601) are distributed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/legalcode.en).
- For a MicrobiomeHD task, cite Duvallet et al. and the original study. The [source and citation table](MicrobiomeHD_attribution_and_licence.md) links each of the 28 dataset IDs to its original publication.
- Code licence: BSD 3-Clause (`LICENSE`)
- Author: Cheng Zhang
  1. School of Chinese Medicine, Li Ka Shing Faculty of Medicine, The University of Hong Kong, Hong Kong SAR, China (correspondence)
  2. Department of Data Science and Artificial Intelligence, Faculty of Computer and Mathematical Sciences, The Hong Kong Polytechnic University, Hong Kong SAR, China

The Metabolomics Workbench snapshot of 5 August 2026 (`mw_catalog.json` in `provenance_inputs.zip`) lists CC BY 4.0 for all 311 studies in this collection. On 23 December 2026, the [Workbench REST API](https://www.metabolomicsworkbench.org/rest/study/study_id/ST/summary) listed [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/deed.en) for the same 311 accessions. Local file timestamps place the source downloads between 5 and 14 August 2026. Check the current study record and applicable terms before reusing source material.

## Contents

| Path | Content |
|---|---|
| `mtbls_screen/` | Evaluation code and repository loaders. |
| `formal_code_sha256.json` | Original SHA-256 values for 18 core files and v1.0.6 hashes for the seven files that differ from the formal run. |
| `documentation_sha256.json` | Hashes of the original manifest, three annotated core files and five supporting files. |
| `scripts/assemble_release.py` | Definitions of the 12 archive tables used by the deposit validator. |
| `scripts/validate_formal_deposit.py`, `scripts/formal_deposit_contract.py` | Validator for the complete 12-table directory. |
| `scripts/restore_omicscv.py` | Verifies both input archives and assembles the complete directory and blinded decisions offline. |
| `scripts/check_formal_code.py` | Checks all 18 core files and the five supporting files against the two manifests. |
| `scripts/rereview_agreement.py` | Compares the archived model decisions with the later model re-review of 258 tasks. |
| `scripts/build_task_flags.py` | Builds `task_flags.csv`, which contains the five rule-based flags included in the data package. |
| `scripts/recompute_fold_auc.py` | Recomputes every fold AUC and pooled out-of-fold AUC from `outer_fold_predictions.csv` with a rank-based estimator written without scikit-learn, and compares them with the stored values. |
| `scripts/export_outer_folds.py` | Exports the training and test rows of every outer split of one task, checked against its checkpoint, so that a new method can be evaluated on the same folds (see below). |
| `scripts/curation/build_rereview_packets.py`, `scripts/curation/compare_rereview.py` | Assemble the model re-review packets and compare the resulting decisions with the archive. These scripts use local source caches and the directory layout of the study. |
| `mtbls_screen/catalog_all.py`, `mtbls_screen/gxa_prefetch.py` | Build the MetaboLights catalogue and record matrix retrieval outcomes for a supplied Expression Atlas catalogue, respectively. |

### Modules in `mtbls_screen/`

- **Repository loaders:** `fetch.py`, `loader.py`, `gxa.py`, `isatab.py`, `mbhd.py`, `mw.py` and `evaluator/raw_loaders.py`.
- **Evaluation pipeline** (`evaluator/`): splitting, fold-fitted preprocessing, the five supervised methods, the paired protocol, checkpoints and the runner.
- **Downstream modules:** aggregation into the canonical tables, quality control, the human-cohort review merge (`evaluator/human_cohort_adjudication.py`), the meta-input join, and unit tests.
- The [catalogue and task selection](#catalogue-and-task-selection) section describes the inputs to the four loaders. The 18 core files exclude the two catalogue scripts listed above.
- **Optional downstream analyses** include `meta_analysis.py`, `meta_models.py` and `meta_sensitivity.py`.

### Versions and file checks

In v1.0.6, eleven of the 18 core files match the original run manifest byte for byte. Renaming the evaluation package to `evaluator` affected imports, paths and identifiers in `evaluator/checkpoints.py`, `evaluator/runner_support.py` and `evaluator/run_benchmark.py`. The default inclusion-list path also changed. The HTTP client identifiers in `fetch.py` and `mbhd.py` identify this repository. Other differences in the loaders are confined to comments and documentation.

Relative to v1.0.6, only comments or docstrings changed in three core files (`gxa.py`, `fetch.py` and `evaluator/protocol.py`) and the packet builder. The checker uses the documentation manifest for these three core files, v1.0.6 release hashes for six and formal-run hashes for nine. It also verifies this README, the citation file, the packet builder, the assembly script and the checker itself.

The archived `code_sha256` covers the file paths and contents used in the formal run. The permutation plan hash (`permutation_plan_sha256`) includes the package name in the algorithm identifier. Both hashes differ between the formal run and v1.0.6. The code hash also depends on comments and docstrings. The rules for deriving permutation and model seeds are unchanged.

The separate reproduction check on 148 tasks used version 1.0.4. Five of its 18 core files differ from version 1.0.6. The differences affect comments and docstrings in `isatab.py`, `mw.py`, `mbhd.py` and `evaluator/runner_support.py`, and the HTTP User-Agent strings in `fetch.py` and `mbhd.py`.

## Environment

The formal run used:
- Python 3.14.3
- NumPy 2.4.4
- pandas 2.3.3
- SciPy 1.17.1
- scikit-learn 1.8.0

The loaders use `requests` 2.33.1 to download source data. The re-review packet builder uses `curl`.

See `requirements.txt` for the dependency versions. The full-cohort test in `mtbls_screen/evaluator/tests/test_cohort.py` requires the local input `mtbls_screen/all_datasets_final.csv`, which is absent from the public code package.

## Catalogue and task selection

Use the 5 August 2026 snapshots in `provenance_inputs.zip` to recover the study population. A fresh repository query can return different records. The archive lists all 3,299 loader candidates in `screening_outcomes.csv`. The 1,102 rows with outcome `ok` correspond to `inclusion_list.csv`. Of these tasks, 1,087 completed the observed evaluation and 1,086 were eligible for analysis.

| Repository | How a record entered screening | Candidates | Included |
|---|---|---:|---:|
| MetaboLights | [catalog_all.py](mtbls_screen/catalog_all.py) screened 3,245 studies for sample, assay and assignment files, an eligible two-class contrast and at least 30 populated sample columns in the assignment file preview. It wrote `catalog_all.json`. | 382 | 261 |
| Expression Atlas | Of 4,562 experiments, 920 listed at least 30 assays and 704 of those listed an eligible factor. [gxa_prefetch.py](mtbls_screen/gxa_prefetch.py) read `gxa_catalog.json`, skipped files reported to exceed 400 MiB and recorded retrieval results in `gxa_prefetch.json`. Only entries with state `ok` advanced. | 676 | 502 |
| Metabolomics Workbench | [mw.list_studies(max_prefix=40)](mtbls_screen/mw.py) queried prefixes `ST0000` through `ST0039`, covering accessions ST000001–ST003999. After deduplication by `study_id`, studies reporting at least 30 samples entered `mw_catalog.json`. Later accession ranges were outside the screen. | 2,212 | 311 |
| MicrobiomeHD | [mbhd.list_archives()](mtbls_screen/mbhd.py) listed files ending in `_results.tar.gz` in the source Zenodo record. The snapshot `mbhd_archives.json` preserves the filenames. | 29 | 28 |

The release includes the selection functions but omits the original scripts that wrote `gxa_catalog.json` and `mw_catalog.json`. To reconstruct the Atlas entries, filter the `experiments` array from `gxa.GXA_JSON` by `numberOfAssays >= 30` and require at least one entry in `experimentalFactors` to pass `gxa.eligible_factor`. Map `experimentAccession`, `numberOfAssays`, `rawExperimentType`, `species` and `experimentalFactors` to `accession`, `n_assays`, `type`, `species` and `factors`, respectively. The Workbench catalogue stores the retained summary records under `studies` after filtering on numeric `number_of_samples`.

When joining MicrobiomeHD filenames to `screening_outcomes.csv`, strip the suffix `_results.tar.gz` from both keys. The excluded study `t1d_mejialeon_results.tar.gz` retains its full filename in the screening table.

### Defining the two classes

Expression Atlas screens declared factors using [gxa.py](mtbls_screen/gxa.py). Both metabolomics repositories use the expressions in [isatab.py](mtbls_screen/isatab.py). A name must match an inclusion expression and avoid all exclusion expressions. Matching ignores case. Some expressions match substrings and others use word boundaries or anchors. For example, `compound` qualifies in Atlas and `diet` qualifies in the metabolomics repositories. MetaboLights also restricts the search to `Factor Value` and `Characteristics` columns, excludes assay and ontology fields, and skips entirely numeric factors with more than ten levels. A match on the name can still admit a technical or placeholder level.

The three loaders rank levels by frequency, retain the top two and choose the qualifying factor with the smallest absolute class-count difference divided by the combined count. Factor names break ties alphabetically. Label 1 denotes the first level in frequency order at selection. Frequencies can tie. Atlas and MetaboLights choose the contrast before matrix alignment, which can change the final class balance. Workbench first intersects the factor table with the analysis containing the most metabolites. MicrobiomeHD assigns label 1 to the most frequent non-control disease state and compares it with the control group.

The [loaders](mtbls_screen/evaluator/raw_loaders.py) require at least 30 aligned observations, 10 observations per class and 20 raw features. For feature-to-sample ratios, use `n_features_raw` and `n_samples` in `run_inventory.csv`. The cohort table's `n_features` is a catalogue-stage count.

After filtering, preprocessing retained at most 5,000 features. The five supervised methods were univariate top-q selection, recursive feature elimination, HT-sPLS, PLS-DA and OPLS-DA.

## Usage

The OmicsCV Pairs archive (reserved DOI `10.5281/zenodo.24071269`) contains five new tables, 1,102 checkpoints, a catalogue and a data dictionary in `OmicsCV_Pairs.zip`. The prediction and diagnostic tables can be used directly. The dictionary describes all 12 tables across both records.

For the full validation workflow, obtain `omics-cv-selection-bias-1.1.0.zip` from the [earlier versioned record](https://doi.org/10.5281/zenodo.24546019). Seven shared tables and the blinded re-review decisions are stored there only. The script checks the SHA-256 of both ZIP files, extracts only the eight required files from the earlier archive and verifies them against their expected hashes. It writes the combined tables and checkpoints to `restored/Formal_Public_Deposit_v3/` and the decisions to `restored/blinded_rereview_decisions.csv`.

Place both ZIP files in the working directory or supply their paths. Run these commands from the repository root with a new output directory.

```bash
python scripts/restore_omicscv.py --archive OmicsCV_Pairs.zip --prior omics-cv-selection-bias-1.1.0.zip --out restored
python scripts/check_formal_code.py
python scripts/validate_formal_deposit.py --root restored/Formal_Public_Deposit_v3
python scripts/rereview_agreement.py --decisions restored/blinded_rereview_decisions.csv --deposit restored/Formal_Public_Deposit_v3
```

The following command recomputes the stored AUCs independently of scikit-learn.

```
python scripts/recompute_fold_auc.py --deposit restored/Formal_Public_Deposit_v3
```

Use a new output filename to rebuild the task flags. The constant-score check reads `outer_fold_predictions.csv` in chunks.

```
python scripts/build_task_flags.py --deposit restored/Formal_Public_Deposit_v3 --out task_flags_rebuilt.csv
```

## Evaluating a new method on the same folds

The records keep the outer splits of every task with an observed evaluation (1,087 tasks), so a new method can be scored on exactly the test observations of the deposited methods.

1. Export the splits of a task:

   ```
   python scripts/export_outer_folds.py --deposit restored/Formal_Public_Deposit_v3 --dataset <dataset_id> --out <dataset_id>_outer_folds.csv
   ```

   Each row describes one observation in one outer split. The export script reads the stored test indices and derives the training indices as their complement. It checks split sizes and labels against the checkpoint and prints the input fingerprint. The field `role` is `train` or `test`. The zero-based `sample_index` identifies the loaded matrix row and matches `test_index` for test observations in `outer_fold_predictions.csv`. The `observed_split_plan_sha256` hash covers both outer and inner splits. The archive omits the individual inner fold assignments.

2. Load the source matrix with the loaders of the formal run. They read the catalogue snapshots, so first copy `catalog_all.json`, `gxa_catalog.json`, `mw_catalog.json` and `mbhd_archives.json` from `provenance_inputs.zip` of the data record into `mtbls_screen/`.

   For a MicrobiomeHD task, also download the study archives first. `mbhd_archives.json` lists their names but not their addresses, and without the archive the loader stops with `KeyError: 'url'`. From `mtbls_screen/`:

   ```python
   import mbhd

   for archive in mbhd.list_archives():   # file list of the MicrobiomeHD record on Zenodo
       if mbhd.fetch(archive) is None:    # saved in mtbls_screen/cache_mbhd/
           print("not downloaded, run again:", archive["key"])
   ```

   Run the following code from `mtbls_screen/`. Downloading source files requires network access.

   ```python
   from evaluator import raw_loaders
   from evaluator.runner_support import dataset_fingerprint

   (platform, entry), = raw_loaders.entries_for_whitelist(["<dataset_id>"])
   dataset, reason = raw_loaders.load_raw(platform, entry)
   print(reason, dataset_fingerprint(dataset)["sha256"])
   ```

   Compare the printed hash with `data_fingerprint_sha256` in `run_inventory.csv`. The fingerprint covers matrix and label values and shapes, ordered feature and sample identifiers, group labels and codes where available, and transform class. Verify the inputs and sample order before using the exported splits.

3. For each outer split, fit the new method, including any preprocessing and tuning, on the `train` rows of `dataset.X` and `dataset.y` only, and score the `test` rows. Compute the AUC of each fold as in `outer_fold_predictions.csv`. For a pooled out-of-fold AUC, first average each observation's scores over the three repeats, as the deposited pooled values were computed.

`dataset.y` equals the exported `label` column; `dataset.groups`, when present, gives the participant groups behind `group_code`. Before comparing a method across many tasks, see the task flags in `task_flags.csv`.

The canonical tables were produced from the checkpoints by `evaluator/aggregate_results.py` (run from `mtbls_screen/` as `python -m evaluator.aggregate_results <checkpoints folder> <output folder> --format csv`, with the defaults of 2,000 bootstrap replicates and seed 20260814). This step was not rerun for the public release.

To repeat the evaluation, the loaders retrieve the source matrices from their original repositories. Copy `inclusion_list.csv` from `provenance_inputs.zip` to `mtbls_screen/` or specify its path with `--whitelist`.

## Checks before pooling tasks

**Within a task.** The loaders look for a complete identifier field across the retained observations. After normalising the field name, they accept `participant`, `subject`, `patient`, `donor` or `individual`, optionally followed by `id` or `identifier`. Of the 192 analysis-eligible tasks evaluated with grouped splits, 54 had just one observation per group. None of the 309 analysis-eligible Workbench tasks had a qualifying field in the parsed factor strings. Unrecognised repeated observations can cross folds and violate exchangeability under sample-level permutation. Check the source design even when `possible_repeated_measures` is false.

**Across tasks.** A shared non-empty `shared_samples_group` in `task_flags.csv` indicates identical ordered sample identifiers. Check project, tissue, platform and participant information as well. For example, [ST000983](https://www.metabolomicsworkbench.org/data/DRCCMetadata.php?Mode=Study&StudyID=ST000983) through [ST000991](https://www.metabolomicsworkbench.org/data/DRCCMetadata.php?Mode=Study&StudyID=ST000991) cover nine platforms in project PR000672. They share a plasma sample set despite different identifiers. Treat related tasks as a cluster or repeat summaries with one task per project. Inspect `technical_or_placeholder_level` before interpreting a contrast biologically, even when `target_is_sex` is true.

**Measurement scale.** Both metabolomics loaders use the `intensity` transform. [Preprocessing](mtbls_screen/evaluator/preprocessing.py) floors finite values at half the smallest positive value in the fitting set before taking the base-2 logarithm. This maps all non-positive values to a single value. Check the deposited scale and any prior transformation in each source study.

## Interpreting paired AUC gaps

In `permutation_summary.csv`, `gap_mean_fold` and `gap_oof` subtract the fold-contained AUC from the pre-split AUC for the mean across folds and the pooled out-of-fold (OOF) predictions, respectively.

Under label exchangeability at the recorded `permutation_unit`, the right-tailed P value compares the observed gap with gaps from the entire pipeline refitted on permuted labels. The pre-split arm still uses all permuted labels to fit its representation. The resulting null can have a positive mean, so this procedure does not test equality of the two AUCs. For 199 completed, valid permutations, `empirical_p_plus_one` equals `(1 + exceedances) / 200`, counting ties as exceedances.

The `is_formal` flag identifies complete primary-null results. Assess independence and label exchangeability from the study design. Within-group permutations are sensitivity analyses. Few groups or few participants with varying labels can limit the number of distinct permutations. The Benjamini–Hochberg adjustment in `bh_fdr` uses separate families by metric and scope, identified by `fdr_family`.

The 95% paired bootstrap interval (`ci_low`, `ci_high` in `dataset_method_uncertainty.csv`) applies only to the pooled OOF gap conditional on the stored predictions. It excludes variation from refitting. A zero-width interval has zero bootstrap variance in these records. For missing intervals, consult `uncertainty_reason`. Check `uncertainty_unit` and `valid_bootstrap_replicates` before combining results.

## Cohort assessment

The screening rule included 62 tasks, excluded 782 and referred 258 for two assessments each by GPT-5.6 Sol in OpenAI Codex. Further instances of the same model adjudicated 47 of the 258 tasks. The archive records 272 inclusions and 830 exclusions. Fields containing `manual` refer to the model review stage.

On 18 October 2026, Claude Opus 5.5 reassessed all 258 referred tasks using evidence packets that omitted the rule outputs, initial decisions and adjudications. The packet builder selected entries with non-missing `reviewer_1_decision` values. The re-review agreed with the archived model decisions on 246 of 258 tasks (Cohen’s κ = 0.86). The `pass` field in `blinded_rereview_decisions.csv` identifies 257 original batch entries and one revised decision for `E-MEXP-433`, marked `second (override)`.

The author manually classified all 67 tasks in a stratified sample against the eligibility criteria. The first worksheet covered 42 referred tasks and 25 tasks classified directly by the rule. The author also checked the other 216 referred tasks manually in a second worksheet. A different model assessed the 67 sampled tasks for comparison with the author’s classifications.

The author examined all 21 tasks flagged by the model comparison or the worksheets. Two archived inclusions compared weight categories (`ob_goodrich`) or age at diagnosis (`E-GEOD-101794`). The author judged both ineligible as disease contrasts. For the other 19 tasks, the worksheets recorded 11 inclusions, seven exclusions and one uncertain classification (`MTBLS4895`). The archive retains its original labels.

## Software development

The author designed the evaluation protocol, wrote the evaluation code and directed software development. The author also wrote and revised the analysis code and verified the handling of repeated observations, data splits and label permutations.

## Funding

This work was supported by the basic research grant from the Research Council of The University of Hong Kong (project code 109003833).
