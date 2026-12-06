"""Recompute the agreement between the deposited human-cohort decisions and the blinded re-review.

The deposited decision of each task is resolved in the documented order:
adjudication_decision, then manual_final_status, then strict_observational_status.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import pandas as pd

COHORT = Path("tables") / "human_cohort_adjudication_v2_manual.csv"


def cohen_kappa(a: pd.Series, b: pd.Series) -> float:
    labels = sorted(set(a) | set(b))
    table = pd.crosstab(a, b).reindex(index=labels, columns=labels, fill_value=0)
    n = table.to_numpy().sum()
    observed = table.to_numpy().trace() / n
    expected = (table.sum(axis=1).to_numpy() * table.sum(axis=0).to_numpy()).sum() / n**2
    return float((observed - expected) / (1 - expected))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--deposit", type=Path, required=True)
    args = parser.parse_args()

    rereview = pd.read_csv(args.decisions, dtype=str).set_index("id")["decision"]
    cohort = pd.read_csv(args.deposit / COHORT, dtype=str).set_index("id")
    resolved = (
        cohort["adjudication_decision"]
        .fillna(cohort["manual_final_status"])
        .fillna(cohort["strict_observational_status"])
    )
    unresolved_by_rule = cohort.index[cohort["strict_observational_status"] == "needs_manual_review"]
    if set(rereview.index) != set(unresolved_by_rule):
        print("The re-review does not cover exactly the tasks the automatic rule left unresolved")
        return 1
    deposited = resolved.loc[rereview.index]
    summary = {
        "n": int(len(rereview)),
        "agree": int((deposited == rereview).sum()),
        "cohen_kappa": round(cohen_kappa(deposited, rereview), 4),
        "deposited_include_rereview_exclude": int(((deposited == "include") & (rereview == "exclude")).sum()),
        "deposited_exclude_rereview_include": int(((deposited == "exclude") & (rereview == "include")).sum()),
        "deposited_include": int((deposited == "include").sum()),
        "rereview_include": int((rereview == "include").sum()),
    }
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
