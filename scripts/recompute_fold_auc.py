"""Recompute every fold AUC and pooled out-of-fold AUC from the deposited predictions.

The estimator is a rank-based (Mann-Whitney) AUC with average ranks for ties, written
without scikit-learn, so that the stored values can be checked independently of the code
that produced them. Scores are parsed at full precision, and pooled out-of-fold (OOF)
scores average each observation's scores in repeat order, as the aggregation did.

Usage:
    python scripts/recompute_fold_auc.py --deposit <unpacked Formal_Public_Deposit_v3> [--tolerance 1e-9]

Exit status 0 when every recomputed value agrees with the stored value within the tolerance.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

PREDICTION_COLUMNS = ["dataset_id", "method", "arm", "outer_index", "repeat", "test_index",
                      "y_true", "y_score", "auc"]


def rank_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Area under the ROC curve from average ranks (ties count one half)."""
    positives = y_true == 1
    n_pos, n_neg = int(positives.sum()), int((~positives).sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    ranks = pd.Series(y_score).rank(method="average").to_numpy()
    return float((ranks[positives].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def recompute(deposit: Path, tolerance: float) -> dict:
    tables = deposit / "tables"
    predictions = pd.read_csv(
        tables / "outer_fold_predictions.csv", usecols=PREDICTION_COLUMNS,
        dtype={"dataset_id": str, "method": str, "arm": str}, float_precision="round_trip",
    )
    fold_keys = ["dataset_id", "method", "arm", "outer_index"]
    fold = predictions.groupby(fold_keys, sort=False).agg(
        stored=("auc", "first"), n_stored=("auc", "nunique"),
        recomputed=("y_true", lambda s: np.nan),
    )
    recomputed = predictions.groupby(fold_keys, sort=False).apply(
        lambda g: rank_auc(g["y_true"].to_numpy(), g["y_score"].to_numpy()), include_groups=False)
    fold["recomputed"] = recomputed
    fold_diff = (fold["recomputed"] - fold["stored"]).abs()
    result = {
        "folds": int(len(fold)),
        "folds_with_one_stored_auc": int(fold["n_stored"].eq(1).sum()),
        "fold_max_abs_diff": float(fold_diff.max()),
        "folds_within_tolerance": int((fold_diff <= tolerance).sum()),
    }

    uncertainty = pd.read_csv(tables / "dataset_method_uncertainty.csv",
                              dtype={"dataset_id": str, "method": str}, float_precision="round_trip")
    # Average exactly as the aggregation did: np.mean over the three repeat scores in
    # repeat order, i.e. ((s0 + s1) + s2) / 3 in float64; other summation orders or
    # compensated sums can move tied scores and change a few AUCs in the third decimal.
    wide = predictions.pivot_table(index=["dataset_id", "method", "arm", "test_index"],
                                   columns="repeat", values="y_score", aggfunc="first")
    repeats = sorted(wide.columns)
    if wide.isna().any().any():
        raise ValueError("Every observation must be scored once in every repeat")
    scores = wide[repeats[0]].to_numpy(dtype=np.float64)
    for repeat in repeats[1:]:
        scores = scores + wide[repeat].to_numpy(dtype=np.float64)
    labels = predictions.groupby(["dataset_id", "method", "arm", "test_index"], sort=False)["y_true"].first()
    pooled = wide.index.to_frame(index=False)
    pooled["y_score"] = scores / float(len(repeats))
    pooled["y_true"] = labels.reindex(wide.index).to_numpy()
    pooled_auc = pooled.groupby(["dataset_id", "method", "arm"], sort=False).apply(
        lambda g: rank_auc(g["y_true"].to_numpy(), g["y_score"].to_numpy()), include_groups=False)
    pooled_auc = pooled_auc.unstack("arm")
    merged = uncertainty.set_index(["dataset_id", "method"]).join(pooled_auc, how="inner")
    pre_diff = (merged["pre_split"] - merged["pre_split_oof_auc"]).abs()
    contained_diff = (merged["fold_contained"] - merged["fold_contained_oof_auc"]).abs()
    result.update({
        "pooled_pairs": int(len(merged)),
        "pooled_max_abs_diff": float(max(pre_diff.max(), contained_diff.max())),
        "pooled_within_tolerance": int(((pre_diff <= tolerance) & (contained_diff <= tolerance)).sum()),
        "tolerance": tolerance,
    })
    result["pass"] = (result["folds_within_tolerance"] == result["folds"]
                      and result["pooled_within_tolerance"] == result["pooled_pairs"]
                      and result["folds_with_one_stored_auc"] == result["folds"])
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--deposit", type=Path, required=True)
    parser.add_argument("--tolerance", type=float, default=1e-9)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    result = recompute(args.deposit, args.tolerance)
    text = json.dumps(result, indent=2)
    print(text)
    if args.json_out:
        args.json_out.write_text(text + "\n", encoding="utf-8")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
