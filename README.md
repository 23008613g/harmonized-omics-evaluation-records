# harmonized-omics-evaluation-records

Version 1.0.6 contains the code for evaluating five supervised feature construction methods across 1,102 public omics datasets and validating the resulting records.

- Data record (reserved DOI) https://doi.org/10.5281/zenodo.24071269
- The author's contributions to the derived records are licensed under CC BY 4.0. Third-party material retains its original terms. The [MicrobiomeHD source data](https://doi.org/10.5281/zenodo.569601) are distributed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/legalcode.en).
- For a MicrobiomeHD task, cite Duvallet et al. and the original study. The [source and citation table](MicrobiomeHD_attribution_and_licence.md) links each of the 28 dataset IDs to its original publication.
- Code licence: BSD 3-Clause (`LICENSE`)
- Author: Cheng Zhang, School of Chinese Medicine, The University of Hong Kong, Hong Kong SAR, China

The Metabolomics Workbench snapshot of 5 August 2026 (`mw_catalog.json` in `provenance_inputs.zip`) lists CC BY 4.0 for all 311 studies in this collection. On 23 December 2026, the [Workbench REST API](https://www.metabolomicsworkbench.org/rest/study/study_id/ST/summary) listed [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/deed.en) for the same 311 accessions. Local file timestamps place the source downloads between 5 and 14 August 2026. Check the current study record and applicable terms before reusing source material.

## Contents

| Path | Content |
|---|---|
| `mtbls_screen/` | Evaluation code and repository loaders. |
| `formal_code_sha256.json` | Original SHA-256 values for 18 core files and release hashes for the seven files that differ. |
| `scripts/assemble_release.py` | Definitions of the 12 archive tables used by the deposit validator. |
| `scripts/validate_formal_deposit.py`, `scripts/formal_deposit_contract.py` | Validator for an unpacked data archive. |
| `scripts/check_formal_code.py` | Checks the 18 core files against `formal_code_sha256.json`. |
| `scripts/rereview_agreement.py` | Compares the archived model decisions with the later model re-review of 258 tasks. |
| `scripts/build_task_flags.py` | Builds `task_flags.csv`, which contains the five rule-based flags included in the data package. |
| `scripts/recompute_fold_auc.py` | Recomputes every fold AUC and pooled out-of-fold AUC from `outer_fold_predictions.csv` with a rank-based estimator written without scikit-learn, and compares them with the stored values. |
| `scripts/export_outer_folds.py` | Exports the training and test rows of every outer split of one task, checked against its checkpoint, so that a new method can be evaluated on the same folds (see below). |
| `scripts/curation/build_rereview_packets.py`, `scripts/curation/compare_rereview.py` | Assemble the model re-review packets and compare the resulting decisions with the archive. These scripts use local source caches and the directory layout of the study. |
| `mtbls_screen/catalog_all.py`, `mtbls_screen/gxa_prefetch.py` | Catalogue-stage code that built the MetaboLights and Expression Atlas catalogue snapshots in `provenance_inputs.zip` of the data record. |

What `mtbls_screen/` contains:
- **Repository loaders:** `fetch.py`, `loader.py`, `gxa.py`, `isatab.py`, `mbhd.py`, `mw.py` and `evaluator/raw_loaders.py`.
- **Evaluation pipeline** (`evaluator/`): splitting, fold-fitted preprocessing, the five supervised methods, the paired protocol, checkpoints and the runner.
- **Downstream modules:** aggregation into the canonical tables, quality control, the human-cohort review merge (`evaluator/human_cohort_adjudication.py`), the meta-input join, and unit tests.
- **Catalogue stage:** `catalog_all.py` and `gxa_prefetch.py` built the MetaboLights and Expression Atlas catalogue snapshots in `provenance_inputs.zip`. These two catalogue scripts are outside the 18 core files. The Metabolomics Workbench catalogue lists studies returned by `mw.list_studies()` with at least 30 samples. The MicrobiomeHD list comes from `mbhd.list_archives()`.
- **Other modules:** the snapshot also holds modules for downstream analyses (`meta_analysis.py`, `meta_models.py`, `meta_sensitivity.py`) that are not needed to use the records.

Eleven of the 18 core files match the original run manifest byte for byte. Renaming the evaluation package to `evaluator` affected imports, paths and identifiers in `evaluator/checkpoints.py`, `evaluator/runner_support.py` and `evaluator/run_benchmark.py`. The default inclusion-list path also changed. The HTTP client identifiers in `fetch.py` and `mbhd.py` identify this repository. Other differences in the loaders are confined to comments and documentation. The checker uses the original hashes for the 11 unchanged files and release hashes for the other seven.

The archived `code_sha256` covers the file paths and contents used in the formal run. The permutation plan hash (`permutation_plan_sha256`) includes the package name in the algorithm identifier. Both hashes therefore differ in this release. The rules for deriving permutation and model seeds are unchanged.

## Environment

The formal run used:
- Python 3.14.3
- NumPy 2.4.4
- pandas 2.3.3
- SciPy 1.17.1
- scikit-learn 1.8.0

`requests` (2.33.1 in this environment) is needed by the loaders that download source data.

See `requirements.txt` for the dependency versions. The full-cohort test in `mtbls_screen/evaluator/tests/test_cohort.py` requires the local input `mtbls_screen/all_datasets_final.csv`, which is absent from the public code package.

## Usage

Download and unpack `Formal_Public_Deposit_v3.zip` from the data record, then:

```
python scripts/check_formal_code.py
python scripts/validate_formal_deposit.py --root <unpacked Formal_Public_Deposit_v3>
python scripts/rereview_agreement.py --decisions blinded_rereview_decisions.csv --deposit <unpacked Formal_Public_Deposit_v3>
```

To check the stored AUCs independently of scikit-learn (about 15 s, needs about 2 GB of memory):

```
python scripts/recompute_fold_auc.py --deposit <unpacked Formal_Public_Deposit_v3>
```

To rebuild the task flags (the fifth flag reads `outer_fold_predictions.csv` in chunks):

```
python scripts/build_task_flags.py --deposit <unpacked Formal_Public_Deposit_v3> --out task_flags.csv
```

## Evaluating a new method on the same folds

The records keep the outer splits of every task with an observed evaluation (1,087 tasks), so a new method can be scored on exactly the test observations of the deposited methods.

1. Export the splits of a task:

   ```
   python scripts/export_outer_folds.py --deposit <unpacked Formal_Public_Deposit_v3> --dataset <dataset_id> --out <dataset_id>_outer_folds.csv
   ```

   The file has one row per outer split and observation; `role` is `train` or `test`, and `sample_index` is the row of the loaded matrix, the same value as `test_index` in `outer_fold_predictions.csv`. The script checks the splits and the labels against the checkpoint and prints the input fingerprint of the task.

2. Load the source matrix with the loaders of the formal run. They read the catalogue snapshots, so first copy `catalog_all.json`, `gxa_catalog.json`, `mw_catalog.json` and `mbhd_archives.json` from `provenance_inputs.zip` of the data record into `mtbls_screen/`.

   For a MicrobiomeHD task, also download the study archives first. `mbhd_archives.json` lists their names but not their addresses, and without the archive the loader stops with `KeyError: 'url'`. From `mtbls_screen/`:

   ```python
   import mbhd

   for archive in mbhd.list_archives():   # file list of the MicrobiomeHD record on Zenodo
       if mbhd.fetch(archive) is None:    # saved in mtbls_screen/cache_mbhd/
           print("not downloaded, run again:", archive["key"])
   ```

   Then, from `mtbls_screen/` (the loaders download the source files, which needs network access):

   ```python
   from evaluator import raw_loaders
   from evaluator.runner_support import dataset_fingerprint

   (platform, entry), = raw_loaders.entries_for_whitelist(["<dataset_id>"])
   dataset, reason = raw_loaders.load_raw(platform, entry)
   print(reason, dataset_fingerprint(dataset)["sha256"])
   ```

   Compare the printed hash with `data_fingerprint_sha256` in `run_inventory.csv`. A mismatch can arise from the matrix values, labels, identifiers, participant groups or transform class. Verify the inputs and sample order before using the exported splits.

3. For each outer split, fit the new method, including any preprocessing and tuning, on the `train` rows of `dataset.X` and `dataset.y` only, and score the `test` rows. Compute the AUC of each fold as in `outer_fold_predictions.csv`. For a pooled out-of-fold AUC, first average each observation's scores over the three repeats, as the deposited pooled values were computed.

`dataset.y` equals the exported `label` column; `dataset.groups`, when present, gives the participant groups behind `group_code`. Before comparing a method across many tasks, see the task flags in `task_flags.csv`.

The canonical tables were produced from the checkpoints by `evaluator/aggregate_results.py` (run from `mtbls_screen/` as `python -m evaluator.aggregate_results <checkpoints folder> <output folder> --format csv`, with the defaults of 2,000 bootstrap replicates and seed 20260814). This step was not rerun for the public release.

Rerunning the evaluation itself needs the source matrices. The loaders download them from the original repositories, and the run needs many CPU hours. The runner reads the frozen inclusion list from `mtbls_screen/inclusion_list.csv` (copy it from `provenance_inputs.zip`) unless `--whitelist` names another file.

## Cohort assessment

The screening rule included 62 tasks, excluded 782 and referred 258 for two assessments each by GPT-5.6 Sol in OpenAI Codex. Further instances of the same model adjudicated 47 of the 258 tasks. The archive records 272 inclusions and 830 exclusions. Fields containing `manual` refer to the model review stage.

On 18 October 2026, Claude Opus 5.5 reassessed all 258 referred tasks using evidence packets that omitted the rule outputs, initial decisions and adjudications. The packet builder selected entries with non-missing `reviewer_1_decision` values. The re-review agreed with the archived model decisions on 246 of 258 tasks (Cohen’s κ = 0.86). The `pass` field in `blinded_rereview_decisions.csv` identifies 257 original batch entries and one revised decision for `E-MEXP-433`, marked `second (override)`.

The author manually classified all 67 tasks in a stratified sample against the eligibility criteria. The first worksheet covered 42 referred tasks and 25 tasks classified directly by the rule. The author also checked the other 216 referred tasks manually in a second worksheet. A different model assessed the 67 sampled tasks for comparison with the author’s classifications.

The author examined all 21 tasks flagged by the model comparison or the worksheets. Two archived inclusions compared weight categories (`ob_goodrich`) or age at diagnosis (`E-GEOD-101794`). The author judged both ineligible as disease contrasts. For the other 19 tasks, the worksheets recorded 11 inclusions, seven exclusions and one uncertain classification (`MTBLS4895`). The archive retains its original labels.

## Software development

The author designed the evaluation protocol, directed all software development, wrote and revised the analysis code, and verified the handling of repeated observations, data splits and label permutations.
