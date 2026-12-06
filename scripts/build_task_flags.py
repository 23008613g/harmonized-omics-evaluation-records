"""Rule-based task flags for the deposited records (task_flags.csv).

The flags are candidates for users to check, not adjudicated labels. They are computed
only from the deposited tables of an unpacked Formal_Public_Deposit_v3 archive:

- possible_repeated_measures: the task has no participant groups, and either (a) one
  level is a "before" state and the other an "after" state (for example Pre/Post,
  Baseline/after, acute/convalescence), (b) one level is the other level with a
  before/after modifier added (for example "post-chemotherapy breast cancer" versus
  "breast cancer"), or (c) the factor name is a time or visit variable. Such tasks may
  be within-participant designs that were resampled and permuted at sample level.
- technical_or_placeholder_level: a level is a quality-control, pooled, blank or solvent
  class, or a placeholder value ("-", "n/a", "not applicable", "NA", "unknown",
  "missing"). "none" is not treated as a placeholder because it often denotes an
  untreated control.
- shared_samples_group: tasks whose ordered sample identifiers have the same SHA-256
  (sample_ids_sha256 in run_inventory.csv) share a group label S01, S02, ...
- target_is_sex: the contrast factor is sex or gender.
- constant_test_scores (added in release 1.0.4): every fold-contained outer fit of the five
  supervised methods gave one and the same score to all observations of its test fold, so
  every fold AUC of that arm is 0.5 whatever the labels. Scores are read from
  outer_fold_predictions.csv at full precision. constant_score_evidence gives the number of
  such fits out of the task's fold-contained fits of the five methods, also when only some
  of them are constant; it is empty when none is.

The first four flags use only the human-cohort table, dataset_eligibility_flow.csv and
run_inventory.csv; constant_test_scores also reads outer_fold_predictions.csv in chunks.

Usage: python scripts/build_task_flags.py --deposit <unpacked Formal_Public_Deposit_v3> --out task_flags.csv
"""
from __future__ import annotations

import argparse
import ast
from pathlib import Path
import re

import pandas as pd

BEFORE = re.compile(r"\b(pre|before|baseline|pre-?treatment|pre-?intervention|admission)\b", re.IGNORECASE)
AFTER = re.compile(r"\b(post|after|follow[- ]?up|post-?treatment|post-?intervention|discharge|"
                   r"convalesc\w*|recovery)\b", re.IGNORECASE)
ACUTE = re.compile(r"\bacute\b", re.IGNORECASE)
MODIFIER = re.compile(r"\b(pre|post|before|after)\b", re.IGNORECASE)
TIME_FACTOR = re.compile(r"\b(time ?points?|timepoint|time|visit|day|week|collection time)\b", re.IGNORECASE)
TECHNICAL_PATTERN = re.compile(r"\b(qc|quality control|pooled|blanks?|solvent)\b", re.IGNORECASE)
PLACEHOLDERS = {"-", "--", "n/a", "na", "not applicable", "not available", "unknown", "missing", "nan", ""}
SEX_PATTERN = re.compile(r"\b(sex|gender)\b", re.IGNORECASE)
SUPERVISED_METHODS = ("top_k", "rfe", "spls", "pls_da", "opls_da")
FIT_KEYS = ["dataset_id", "method", "outer_index"]
CHUNK_ROWS = 500_000


def constant_score_counts(tables: Path, chunk_rows: int = CHUNK_ROWS) -> pd.DataFrame:
    """Per task: fold-contained outer fits of the five supervised methods ("fits") and those
    whose test observations all received the same score ("constant_fits")."""
    parts = []
    columns = ["dataset_id", "method", "arm", "outer_index", "y_score"]
    with (tables / "outer_fold_predictions.csv").open("rb") as handle:
        for chunk in pd.read_csv(handle, usecols=columns, chunksize=chunk_rows,
                                 dtype={"dataset_id": str, "method": str, "arm": str},
                                 float_precision="round_trip"):
            chunk = chunk[chunk["arm"].eq("fold_contained") & chunk["method"].isin(SUPERVISED_METHODS)]
            parts.append(chunk.groupby(FIT_KEYS)["y_score"].agg(["min", "max"]))
    # A fit can span two chunks, so the minima and maxima are combined before comparing them.
    fits = pd.concat(parts).groupby(level=FIT_KEYS).agg({"min": "min", "max": "max"})
    constant = fits["min"].eq(fits["max"]).astype(int)
    counts = constant.groupby(level="dataset_id").agg(["sum", "size"])
    return counts.rename(columns={"sum": "constant_fits", "size": "fits"})


def _levels(value: str) -> list[str]:
    try:
        parsed = ast.literal_eval(value)
        return [str(item) for item in parsed]
    except (ValueError, SyntaxError):
        return [str(value)]


def build_flags(deposit: Path) -> pd.DataFrame:
    tables = deposit / "tables"
    cohort = pd.read_csv(tables / "human_cohort_adjudication_v2_manual.csv", dtype=str)
    eligibility = pd.read_csv(tables / "dataset_eligibility_flow.csv")
    inventory = pd.read_csv(tables / "run_inventory.csv",
                            usecols=["dataset_id", "groups_available", "sample_ids_sha256"])
    frame = (cohort[["id", "repository", "phenotype", "levels"]]
             .rename(columns={"id": "dataset_id"})
             .merge(eligibility[["dataset_id", "analysis_eligible", "classification"]], on="dataset_id")
             .merge(inventory, on="dataset_id"))
    if len(frame) != len(cohort):
        raise ValueError("Tables do not share the same dataset identifiers")
    scores = constant_score_counts(tables)
    if not set(scores.index) <= set(frame["dataset_id"]):
        raise ValueError("outer_fold_predictions.csv holds tasks absent from the other tables")

    rows = []
    shared = frame["sample_ids_sha256"].dropna().value_counts()
    shared = shared[shared > 1]
    group_labels = {digest: f"S{i:02d}" for i, digest in enumerate(sorted(shared.index), start=1)}
    for record in frame.itertuples(index=False):
        levels = _levels(record.levels)
        grouped = record.groups_available is True or str(record.groups_available) == "True"
        time_hits = []
        if len(levels) == 2:
            first, second = levels
            for a, b in ((first, second), (second, first)):
                if BEFORE.search(a) and AFTER.search(b):
                    time_hits.append("before/after levels")
                if ACUTE.search(a) and re.search(r"(?i)convalesc|recovery", b):
                    time_hits.append("acute/convalescence levels")
                core = MODIFIER.sub("", a).strip(" -_").lower()
                if MODIFIER.search(a) and core and core != a.lower() and b.strip().lower() in core \
                        and len(b.strip()) >= 4:
                    time_hits.append("level with before/after modifier")
        if TIME_FACTOR.search(str(record.phenotype)):
            time_hits.append("time or visit factor")
        time_hits = sorted(set(time_hits))
        technical = [lv for lv in levels if TECHNICAL_PATTERN.search(lv)]
        placeholder = [lv for lv in levels if lv.strip().lower() in PLACEHOLDERS]
        fits, constant = ((int(scores.at[record.dataset_id, "fits"]),
                           int(scores.at[record.dataset_id, "constant_fits"]))
                          if record.dataset_id in scores.index else (0, 0))
        rows.append({
            "dataset_id": record.dataset_id,
            "repository": record.repository,
            "analysis_eligible": bool(record.analysis_eligible),
            "classification": record.classification,
            "possible_repeated_measures": bool(time_hits) and not grouped,
            "repeated_measures_evidence": "; ".join(time_hits) if time_hits and not grouped else "",
            "technical_or_placeholder_level": bool(technical or placeholder),
            "level_flag_evidence": "; ".join(technical + placeholder),
            "shared_samples_group": group_labels.get(record.sample_ids_sha256, ""),
            "target_is_sex": bool(SEX_PATTERN.search(str(record.phenotype))),
            "constant_test_scores": fits > 0 and constant == fits,
            "constant_score_evidence": f"{constant} of {fits} fold-contained fits" if constant else "",
        })
    return pd.DataFrame(rows).sort_values("dataset_id").reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--deposit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit(f"Refusing to overwrite {args.out}")
    flags = build_flags(args.deposit)
    flags.to_csv(args.out, index=False, lineterminator="\n")
    eligible = flags[flags["analysis_eligible"]]
    print(f"rows {len(flags)}; analysis-eligible {len(eligible)}")
    for column in ("possible_repeated_measures", "technical_or_placeholder_level", "target_is_sex",
                   "constant_test_scores"):
        print(f"{column}: {int(flags[column].sum())} of all, {int(eligible[column].sum())} analysis-eligible")
    grouped = flags[flags["shared_samples_group"] != ""]
    print(f"shared_samples_group: {grouped['shared_samples_group'].nunique()} groups, {len(grouped)} tasks, "
          f"{int(grouped['analysis_eligible'].sum())} analysis-eligible")


if __name__ == "__main__":
    main()
