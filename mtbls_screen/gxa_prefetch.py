"""Download every catalogued Expression Atlas experiment.

Loading is download-bound, not compute-bound: matrices run to tens of
megabytes and one worker would take about a day. Fetching is therefore
done up front with a modest thread pool, after which the analysis runs
against a warm cache and is limited only by CPU.

Usage:  python3 gxa_prefetch.py [n_experiments] [workers]
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from fetch import get_binary                                   # noqa: E402
from gxa import GXA_FTP, list_files, read_sdrf                 # noqa: E402

ROOT = Path(__file__).parent
CAT = ROOT / "gxa_catalog.json"
OUT = ROOT / "gxa_prefetch.json"

MATRIX_SUFFIXES = ("-raw-counts.tsv", "-normalized-expressions.tsv",
                   "-tpms.tsv", "-fpkms.tsv")

# A handful of baseline atlases run to hundreds of megabytes and hold
# thousands of assays across tissues or cell lines rather than a
# case-control contrast. They contribute nothing here and would dominate
# the download time, so they are skipped on size before being fetched.
MAX_MATRIX_BYTES = 400 * 1024 * 1024


def _too_large(url: str) -> bool:
    import requests
    try:
        r = requests.head(url, timeout=30, allow_redirects=True)
        n = int(r.headers.get("Content-Length", 0))
        return n > MAX_MATRIX_BYTES
    except Exception:
        return False


def prefetch(entry: dict) -> dict:
    acc = entry["accession"]
    try:
        files = list_files(acc)
        if not files:
            return {"accession": acc, "state": "no_listing"}
        if read_sdrf(acc) is None:
            return {"accession": acc, "state": "no_sdrf"}

        got = None
        for suf in MATRIX_SUFFIXES:
            for f in [x for x in files if x.endswith(suf)]:
                url = f"{GXA_FTP}/{acc}/{f}"
                if _too_large(url):
                    continue
                p = get_binary(url, key=f"gxa_mat_{acc}_{f}")
                if p is not None:
                    got = f
                    break
            if got:
                break
        if not got:
            return {"accession": acc, "state": "no_matrix"}
        return {"accession": acc, "state": "ok", "matrix": got}
    except Exception as exc:
        return {"accession": acc,
                "state": f"error: {type(exc).__name__}"[:60]}


def main() -> int:
    cat = json.loads(CAT.read_text())["experiments"]
    if len(sys.argv) > 1:
        cat = cat[:int(sys.argv[1])]
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 10

    done = {}
    if OUT.exists():
        done = {r["accession"]: r for r in json.loads(OUT.read_text())}
    todo = [e for e in cat if e["accession"] not in done]
    print(f"catalogued {len(cat)}   cached {len(done)}   to fetch "
          f"{len(todo)}   workers {workers}", flush=True)

    out = list(done.values())
    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(prefetch, e): e["accession"] for e in todo}
        for i, f in enumerate(as_completed(futs), 1):
            out.append(f.result())
            if i % 20 == 0 or i == len(todo):
                el = time.time() - t0
                ok = sum(1 for r in out if r["state"] == "ok")
                print(f"  {i}/{len(todo)}  ok={ok}  "
                      f"{i/el*60:.0f}/min  eta {(len(todo)-i)*el/i/60:.0f} min",
                      flush=True)
                OUT.write_text(json.dumps(out, indent=1))

    OUT.write_text(json.dumps(out, indent=1))
    from collections import Counter
    for s, c in Counter(r["state"] for r in out).most_common():
        print(f"  {c:5d}  {s}")
    print(f"Saved -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
