"""Verify the evaluation files using the v1.0.6 and documentation manifests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
# SHA-256 of formal_code_sha256.json at tag v1.0.6.
V106_MANIFEST_SHA256 = "47f631501bd41092d6c3d48c0fffebec0d7451f2007eda0028689eb11715a6fa"
ANNOTATED_CORE = {"gxa.py", "fetch.py", "evaluator/protocol.py"}
SUPPORT = {
    "CITATION.cff",
    "scripts/restore_omicscv.py",
    "README.md",
    "scripts/check_formal_code.py",
    "scripts/curation/build_rereview_packets.py",
}


def expected_hashes() -> dict[str, str]:
    documentation = json.loads((ROOT / "documentation_sha256.json").read_bytes())
    if documentation["base_release"] != "v1.0.6":
        raise ValueError("Expected v1.0.6 as the base release")
    if set(documentation["core"]) != ANNOTATED_CORE or set(documentation["support"]) != SUPPORT:
        raise ValueError("Unexpected file list in documentation manifest")
    if documentation["base_manifest_sha256"] != V106_MANIFEST_SHA256:
        raise ValueError("The documentation manifest cites a different v1.0.6 baseline")
    saved = (ROOT / "formal_code_sha256.json").read_bytes()
    if hashlib.sha256(saved).hexdigest() != V106_MANIFEST_SHA256:
        raise ValueError("The original formal_code_sha256.json manifest has changed")
    reference = json.loads(saved)
    run, release = reference["run_manifest"], reference["release"]
    if len(run) != 18 or len(release) != 7 or not (set(release) | ANNOTATED_CORE) <= set(run):
        raise ValueError("Unexpected formal or release file list")
    core = run | release | documentation["core"]
    return {f"mtbls_screen/{name}": digest for name, digest in core.items()} | documentation["support"]


def main() -> int:
    try:
        expected = expected_hashes()
        failed = [
            name for name, digest in expected.items()
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest
        ]
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(f"Cannot verify repository files ({exc})", file=sys.stderr)
        return 1
    if failed:
        print("SHA-256 mismatch for " + ", ".join(failed), file=sys.stderr)
        return 1
    print("PASS  Evaluation code based on v1.0.6. "
          "Verified 18 core files and 5 supporting files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
