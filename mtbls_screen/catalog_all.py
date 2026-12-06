"""How many public MetaboLights studies are analysable at all?

The nuisance-variable catalogue answers a narrow question and keeps only
8% of the repository. Most analyses need far less: a feature matrix and
a binary phenotype. This script measures how large that pool actually
is, because it sets the ceiling on the real-data component of anything
built from this repository.

Two cheap stages, so that multi-megabyte tables are only downloaded when
they can still qualify:

  1. the sample file (small) -- is there a binary phenotype with enough
     samples per class?
  2. a 64 KB Range request on the assignment file -- does it carry
     enough sample columns, and are the intensities actually populated?
     Many public MAFs contain annotations and no data.

Both stages are deliberately permissive; the definitive join happens at
analysis time.
"""
from __future__ import annotations

import io
import json
import re
import warnings
from collections import Counter
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")

from fetch import BASE, WS, get, list_dir, parallel
from isatab import MIN_PER_CLASS, MIN_SAMPLES, binary_contrasts

ROOT = Path(__file__).parent
OUT = ROOT / "catalog_all.json"
HEAD_BYTES = 65536

# MAF columns that describe the feature rather than a sample
MAF_META = re.compile(
    r"database_identifier|chemical_formula|smiles|inchi|"
    r"metabolite_identification|mass_to_charge|fragmentation|"
    r"modifications|charge|retention_time|taxid|species|database|"
    r"reliability|uri|search_engine|chemical_shift|multiplicity|"
    r"^unnamed|^sample_measurement$|_id$|^id$",
    re.I,
)


def sample_like_columns(cols) -> list[str]:
    return [c for c in cols if not MAF_META.search(str(c))]


def head_frame(text: str) -> pd.DataFrame | None:
    lines = text.split("\n")
    if len(lines) < 4:
        return None
    try:
        return pd.read_csv(io.StringIO("\n".join(lines[:-1])), sep="\t",
                           dtype=str, low_memory=False,
                           on_bad_lines="skip")
    except Exception:
        return None


def maf_is_populated(study: str, fname: str) -> tuple[bool, int]:
    """Does this assignment file carry numeric intensities for enough
    samples? Returns (usable, n_sample_columns)."""
    text = get(f"{BASE}/{study}/{fname}", key=f"h64_{study}_{fname}",
               head_bytes=HEAD_BYTES)
    if not text:
        return False, 0
    df = head_frame(text)
    if df is None or df.empty:
        return False, 0
    cand = sample_like_columns(df.columns)
    if len(cand) < MIN_SAMPLES:
        return False, len(cand)
    sub = df[cand].apply(pd.to_numeric, errors="coerce")
    # a column counts only if the leading rows hold real numbers
    filled = (sub.notna().mean(axis=0) > 0.5).sum()
    return bool(filled >= MIN_SAMPLES), int(filled)


def probe(study: str) -> dict | None:
    files = list_dir(study)
    if not files:
        return None
    samples = [f for f in files if f.startswith("s_") and f.endswith(".txt")]
    assays = [f for f in files if f.startswith("a_") and f.endswith(".txt")]
    mafs = [f for f in files if f.startswith("m_")
            and f.endswith((".tsv", ".txt"))]
    if not (samples and assays and mafs):
        return {"study": study, "stage": "missing_isatab"}

    text = get(f"{BASE}/{study}/{samples[0]}", key=f"f_{study}_{samples[0]}")
    if not text:
        return {"study": study, "stage": "no_sample_file"}
    try:
        sdf = pd.read_csv(io.StringIO(text), sep="\t", dtype=str,
                          low_memory=False, on_bad_lines="skip")
    except Exception:
        return {"study": study, "stage": "unparsable_sample_file"}

    contrasts = binary_contrasts(sdf)
    if not contrasts:
        return {"study": study, "stage": "no_binary_phenotype"}

    best_maf, best_n = None, 0
    for m in mafs:
        ok, n = maf_is_populated(study, m)
        if n > best_n:
            best_maf, best_n = m, n
        if ok:
            return {"study": study, "stage": "analysable",
                    "sample_file": samples[0], "assay_files": assays,
                    "maf_files": [m] + [x for x in mafs if x != m],
                    "n_sample_cols": n,
                    "n_contrasts": len(contrasts),
                    "contrasts": [
                        {"name": c.name, "pos": c.level_pos,
                         "neg": c.level_neg, "n_pos": c.n_pos,
                         "n_neg": c.n_neg} for c in contrasts],
                    }
    return {"study": study, "stage": "maf_not_populated",
            "n_sample_cols": best_n, "maf": best_maf}


def main() -> int:
    studies = json.loads(get(f"{WS}/studies", key="studies.json"))["content"]
    print(f"public studies: {len(studies)}")
    print(f"criteria: binary phenotype with >= {MIN_PER_CLASS} per class, "
          f">= {MIN_SAMPLES} populated sample columns\n")

    res = [r for r in parallel(probe, studies, desc="probe") if r]
    stages = Counter(r["stage"] for r in res)

    ok = [r for r in res if r["stage"] == "analysable"]
    print(f"\n{'stage':<28} {'n':>6}")
    print("-" * 36)
    for s, c in stages.most_common():
        print(f"{s:<28} {c:>6}")
    print(f"\nANALYSABLE: {len(ok)} / {len(studies)} "
          f"({100*len(ok)/len(studies):.1f}%)")

    if ok:
        n = pd.Series([r["n_sample_cols"] for r in ok])
        k = pd.Series([r["n_contrasts"] for r in ok])
        print(f"  sample columns : median {int(n.median())}, "
              f"range {n.min()}-{n.max()}")
        print(f"  studies with n >= 100 : {(n >= 100).sum()}")
        print(f"  binary contrasts per study: median {int(k.median())}, "
              f"max {k.max()}")
        print(f"  total binary contrasts available: {int(k.sum())}")

        names = Counter()
        for r in ok:
            for c in r["contrasts"]:
                m = re.search(r"\[(.*)\]", c["name"])
                names[(m.group(1) if m else c["name"]).lower()] += 1
        print("\n  most common phenotype variables:")
        for name, c in names.most_common(20):
            print(f"    {c:5d}  {name[:60]}")

    OUT.write_text(json.dumps(
        {"n_public": len(studies), "stages": dict(stages),
         "n_analysable": len(ok), "studies": ok}, indent=2))
    print(f"\nSaved -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
