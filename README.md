# harmonized-omics-evaluation-records

Code that generated and validates the records described in the Data Descriptor
"Harmonized evaluation records for supervised feature construction across 1,102 public omics datasets".

- Data record: https://doi.org/10.5281/zenodo.24071269 (derived records under CC BY 4.0; the source data keep their original terms, including CC BY-NC 4.0 for MicrobiomeHD)
- Code licence: BSD 3-Clause (`LICENSE`)
- Author: Cheng Zhang, School of Chinese Medicine, The University of Hong Kong, Hong Kong SAR, China

## Contents

| Path | Content |
|---|---|
| `mtbls_screen/` | Snapshot of the evaluation code used in the formal run. |
| `formal_code_sha256.json` | SHA-256 of the 18 core files: the values recorded in the run manifest and, for the three files edited for the public release, their release values. |
| `scripts/validate_formal_deposit.py`, `scripts/formal_deposit_contract.py` | Validator for an unpacked data archive. |
| `scripts/check_formal_code.py` | Checks the 18 core files against `formal_code_sha256.json`. |
| `scripts/rereview_agreement.py` | Recomputes the agreement between the deposited human-cohort decisions and the blinded re-review. |
| `scripts/build_task_flags.py` | Builds `task_flags.csv`, the rule-based candidate flags published with the data record (five flags). |
| `scripts/recompute_fold_auc.py` | Recomputes every fold AUC and pooled out-of-fold AUC from `outer_fold_predictions.csv` with a rank-based estimator written without scikit-learn, and compares them with the stored values. |
| `scripts/export_outer_folds.py` | Exports the training and test rows of every outer split of one task, checked against its checkpoint, so that a new method can be evaluated on the same folds (see below). |
| `scripts/curation/build_rereview_packets.py`, `scripts/curation/compare_rereview.py` | Code that built the evidence packets for the blinded re-review (repository metadata only; original reviews never read) and merged and compared its decisions. They ran in the original project layout and read local caches. |
| `mtbls_screen/catalog_all.py`, `mtbls_screen/gxa_prefetch.py` | Catalogue-stage code that built the MetaboLights and Expression Atlas catalogue snapshots in `provenance_inputs.zip` of the data record. |

What `mtbls_screen/` contains:
- **Repository loaders:** `fetch.py`, `loader.py`, `gxa.py`, `isatab.py`, `mbhd.py`, `mw.py` and `evaluator/raw_loaders.py`.
- **Evaluation pipeline** (`evaluator/`): splitting, fold-fitted preprocessing, the five supervised methods, the paired protocol, checkpoints and the runner.
- **Downstream modules:** aggregation into the canonical tables, quality control, the human-cohort review merge (`evaluator/human_cohort_adjudication.py`), the meta-input join, and unit tests.
- **Catalogue stage:** `catalog_all.py` and `gxa_prefetch.py` built the MetaboLights and Expression Atlas catalogues; the Metabolomics Workbench catalogue lists the studies returned by `mw.list_studies()` with at least 30 samples, and the MicrobiomeHD list comes from `mbhd.list_archives()`. These files are not among the 18 hash-bound core files.
- **Other modules:** the snapshot also holds modules for downstream analyses (`meta_analysis.py`, `meta_models.py`, `meta_sensitivity.py`) that are not needed to use the records.

For the public release the evaluation package was renamed `evaluator`. Three of the 18 core files were edited accordingly: `evaluator/checkpoints.py` in an import statement, `evaluator/runner_support.py` in an import statement and in the file paths of the code fingerprint, and `evaluator/run_benchmark.py` in its import statements, the identifier of the permutation plan, a progress message, the first line of its docstring and the default input and output paths. The other 15 core files are byte-identical to those recorded in the run manifest; `scripts/check_formal_code.py` checks them against the run-manifest hashes and the three edited files against their release hashes.

`code_sha256` and `permutation_plan_sha256` in the records identify the code snapshot and the permutation plans of the formal run. The package name enters both hashes, so this copy does not reproduce them. No evaluation output depends on them: the label permutations and the model seeds are derived from the base seed and from dataset, method, fold and permutation identifiers.

## Environment

The formal run used:
- Python 3.14.3
- NumPy 2.4.4
- pandas 2.3.3
- SciPy 1.17.1
- scikit-learn 1.8.0

`requests` (2.33.1 in this environment) is needed by the loaders that download source data.

See `requirements.txt`.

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

2. Load the source matrix with the loaders of the formal run. They read the catalogue snapshots, so first copy `catalog_all.json`, `gxa_catalog.json`, `mw_catalog.json` and `mbhd_archives.json` from `provenance_inputs.zip` of the data record into `mtbls_screen/`. Then, from `mtbls_screen/` (the loaders download the source files, which needs network access):

   ```python
   from evaluator import raw_loaders
   from evaluator.runner_support import dataset_fingerprint

   (platform, entry), = raw_loaders.entries_for_whitelist(["<dataset_id>"])
   dataset, reason = raw_loaders.load_raw(platform, entry)
   print(reason, dataset_fingerprint(dataset)["sha256"])
   ```

   The printed hash must equal `data_fingerprint_sha256` of the task in `run_inventory.csv`. If it differs, the source files have changed since the formal run and the exported rows no longer index the same observations; report such a case rather than mixing it with the deposited records.

3. For each outer split, fit the new method, including any preprocessing and tuning, on the `train` rows of `dataset.X` and `dataset.y` only, and score the `test` rows. Compute the AUC of each fold as in `outer_fold_predictions.csv`. For a pooled out-of-fold AUC, first average each observation's scores over the three repeats, as the deposited pooled values were computed.

`dataset.y` equals the exported `label` column; `dataset.groups`, when present, gives the participant groups behind `group_code`. Before comparing a method across many tasks, see the task flags in `task_flags.csv`.

The canonical tables were produced from the checkpoints by `evaluator/aggregate_results.py` (run from `mtbls_screen/` as `python -m evaluator.aggregate_results <checkpoints folder> <output folder> --format csv`, with the defaults of 2,000 bootstrap replicates and seed 20260814). This step was not rerun for the public release.

Rerunning the evaluation itself needs the source matrices. The loaders download them from the original repositories, and the run needs many CPU hours. The runner reads the frozen inclusion list from `mtbls_screen/inclusion_list.csv` (copy it from `provenance_inputs.zip`) unless `--whitelist` names another file.

## Use of AI tools

LLM tools wrote and reviewed much of this code. The Methods of the Data Descriptor give the full statement under "Use of AI tools".

- OpenAI Codex (GPT-6 Astra) wrote the evaluation, aggregation and validation code.
- Anthropic Claude (Opus 5 and 5.5; Fable 5, 5.1 and 5.2) wrote the first versions of the catalogue-stage code (`mtbls_screen/catalog_all.py`, `mtbls_screen/gxa_prefetch.py`) and of six of the seven repository loaders (`fetch.py`, `loader.py`, `gxa.py`, `isatab.py`, `mbhd.py`, `mw.py`). It later wrote `scripts/build_task_flags.py`, `scripts/recompute_fold_auc.py` and `scripts/export_outer_folds.py`. Claude also reviewed the code.
- The author checked the code and takes full responsibility for it.

## Versions

Version 1.0.4 is the first public release. Earlier versions were internal and are not published.
