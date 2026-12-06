"""Check the 18 core files of the formal run against formal_code_sha256.json.

Fifteen files must match the hashes recorded in the run manifest. The three files edited for the
public release, when the evaluation package was renamed (see README), must match their release hashes.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    reference = json.loads((ROOT / "formal_code_sha256.json").read_text())
    run_manifest, release = reference["run_manifest"], reference["release"]
    unknown = sorted(set(release) - set(run_manifest))
    if unknown:
        print("Release hashes for files that are not core files:", ", ".join(unknown))
        return 1
    failed = [
        rel for rel in run_manifest
        if hashlib.sha256((ROOT / "mtbls_screen" / rel).read_bytes()).hexdigest()
        != release.get(rel, run_manifest[rel])
    ]
    if failed:
        print("Files differ from formal_code_sha256.json:", ", ".join(failed))
        return 1
    print(f"PASS: {len(run_manifest) - len(release)} of {len(run_manifest)} core files match the run manifest; "
          f"the {len(release)} files edited for the public release ({', '.join(sorted(release))}) "
          "match their release hashes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
