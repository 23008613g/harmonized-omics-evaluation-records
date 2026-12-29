"""Export the outer cross-validation splits of one task from the deposited records.

With these splits a new method can be evaluated on exactly the test observations of the
deposited records. The splits are read from the task's checkpoint in an unpacked
Formal_Public_Deposit_v3 archive. For every outer split the checkpoint stores the test
indices (rows of the loaded matrix) and the size of the training set; the training indices
are the remaining rows. Before anything is written, the script checks that:

- the five supervised methods, both protocol arms and the L1-logistic reference used the
  same test indices on every outer split;
- every observation is tested exactly once in each repeat, and the training and test sizes
  equal those stored in the checkpoint;
- the labels collected from the test folds agree across repeats and reproduce the label hash
  (y_int64_sha256) of the checkpoint's input fingerprint.

The output CSV has one row per outer split and observation: dataset_id, outer_index, repeat,
fold, role (train or test), sample_index (the row of the loaded matrix, as test_index in
outer_fold_predictions.csv), label and, for tasks with participant groups, group_code. The
script prints the input fingerprint, which a matrix reloaded from the source repository must
reproduce (README.md, "Evaluating a new method on the same folds").

Usage:
    python scripts/export_outer_folds.py --deposit <unpacked Formal_Public_Deposit_v3> \\
        --dataset <dataset_id> --out <dataset_id>_outer_folds.csv
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import struct
from typing import Any

SUPERVISED_METHODS = ("top_k", "rfe", "spls", "pls_da", "opls_da")
ARMS = ("pre_split_folds", "fold_contained_folds")
COLUMNS = ("dataset_id", "outer_index", "repeat", "fold", "role", "sample_index", "label", "group_code")


def _canonical_json(value: Any) -> bytes:
    """The canonical JSON of the evaluation code (mtbls_screen/evaluator/checkpoints.py)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def label_hash(labels: list[int]) -> str:
    """y_int64_sha256 of the input fingerprint (mtbls_screen/evaluator/runner_support.py)."""
    header = hashlib.sha256(_canonical_json({"shape": [len(labels)], "dtype": "<i8"})).hexdigest()
    digest = hashlib.sha256(header.encode())
    digest.update(struct.pack(f"<{len(labels)}q", *labels))
    return digest.hexdigest()


def load_checkpoint(deposit: Path, dataset_id: str) -> dict[str, Any]:
    path = deposit / "checkpoints" / f"{dataset_id}.json.gz"
    if not path.is_file():
        raise SystemExit(f"No checkpoint for {dataset_id} in {path.parent}")
    return json.loads(gzip.decompress(path.read_bytes()))


def _fold_lists(checkpoint: dict[str, Any]) -> list[tuple[str, list[dict[str, Any]]]]:
    """The stored folds of every method and arm, with the reference model last."""
    observed = checkpoint.get("observed") or {}
    methods = observed.get("methods") or {}
    if set(methods) != set(SUPERVISED_METHODS):
        raise SystemExit(f"{checkpoint.get('dataset_id')} has no complete observed evaluation; "
                         "see its reason_code in dataset_eligibility_flow.csv")
    lists = [(f"{method}:{arm}", methods[method]["observed"][arm])
             for method in SUPERVISED_METHODS for arm in ARMS]
    lists.append(("baseline_l1:fold_contained", observed["baseline_l1"]["folds"]))
    return lists


def outer_splits(checkpoint: dict[str, Any]) -> list[dict[str, Any]]:
    """Checked outer splits: outer_index, repeat, fold, train and test indices."""
    lists = _fold_lists(checkpoint)
    reference = lists[0][1]
    key = [(f["outer_index"], f["repeat"], f["fold"], tuple(f["test_indices"])) for f in reference]
    for name, folds in lists[1:]:
        if [(f["outer_index"], f["repeat"], f["fold"], tuple(f["test_indices"])) for f in folds] != key:
            raise ValueError(f"{name} used other test indices than {lists[0][0]}")
    n = int(checkpoint["metadata"]["n_samples"])
    splits, tested = [], {}
    for fold in reference:
        test = [int(index) for index in fold["test_indices"]]
        members = set(test)
        if len(members) != len(test) or not members <= set(range(n)):
            raise ValueError(f"Outer split {fold['outer_index']}: invalid test indices")
        train = [index for index in range(n) if index not in members]
        if (len(train), len(test)) != (fold["train_size"], fold["test_size"]):
            raise ValueError(f"Outer split {fold['outer_index']}: sizes differ from the checkpoint")
        tested.setdefault(fold["repeat"], []).extend(test)
        splits.append({"outer_index": fold["outer_index"], "repeat": fold["repeat"],
                       "fold": fold["fold"], "train": train, "test": test})
    for repeat, indices in tested.items():
        if sorted(indices) != list(range(n)):
            raise ValueError(f"Repeat {repeat} does not test every observation exactly once")
    return splits


def labels_from_folds(checkpoint: dict[str, Any]) -> list[int]:
    """The label vector, read from the test folds and checked against the input fingerprint."""
    n = int(checkpoint["metadata"]["n_samples"])
    labels: list[int | None] = [None] * n
    for fold in _fold_lists(checkpoint)[0][1]:
        for index, label in zip(fold["test_indices"], fold["y_true"], strict=True):
            if labels[index] is not None and labels[index] != int(label):
                raise ValueError(f"Observation {index} has different labels in different folds")
            labels[index] = int(label)
    if any(label is None for label in labels):
        raise ValueError("Some observations are never tested")
    checked = [int(label) for label in labels if label is not None]
    if label_hash(checked) != checkpoint["data_fingerprint"]["y_int64_sha256"]:
        raise ValueError("The labels do not reproduce y_int64_sha256 of the input fingerprint")
    return checked


def export(checkpoint: dict[str, Any], out: Path) -> int:
    splits = outer_splits(checkpoint)
    labels = labels_from_folds(checkpoint)
    codes = (checkpoint["observed"].get("data_provenance") or {}).get("group_codes")
    if codes is not None and len(codes) != len(labels):
        raise ValueError("Group codes do not cover every observation")
    rows = 0
    with out.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(COLUMNS)
        for split in splits:
            for role in ("train", "test"):
                for index in split[role]:
                    group = "" if codes is None else codes[index]
                    writer.writerow((checkpoint["dataset_id"], split["outer_index"], split["repeat"],
                                     split["fold"], role, index, labels[index], group))
                    rows += 1
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--deposit", type=Path, required=True, help="unpacked Formal_Public_Deposit_v3")
    parser.add_argument("--dataset", required=True, help="dataset_id of the task")
    parser.add_argument("--out", type=Path, required=True, help="CSV file to create")
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit(f"Refusing to overwrite {args.out}")
    checkpoint = load_checkpoint(args.deposit, args.dataset)
    rows = export(checkpoint, args.out)
    observed, fingerprint = checkpoint["observed"], checkpoint["data_fingerprint"]
    print(f"{args.dataset}: {checkpoint['metadata']['n_samples']} observations, "
          f"{len(observed['outer_fold_preprocessing'])} outer splits "
          f"({observed['split_strategy']}, {observed['effective_outer_splits']} folds); "
          f"{rows:,} rows written to {args.out}")
    print(f"input fingerprint: sha256 {fingerprint['sha256']} (data_fingerprint_sha256 in run_inventory.csv)")
    print(f"  x_shape {fingerprint['x_shape']}, x_float64_sha256 {fingerprint['x_float64_sha256']}")
    print(f"  transform_kind {fingerprint['transform_kind']}")


if __name__ == "__main__":
    main()
