"""Restore the OmicsCV Pairs validation directory offline from two Zenodo ZIPs.

python scripts/restore_omicscv.py --archive OmicsCV_Pairs.zip \\
    --prior omics-cv-selection-bias-1.1.0.zip --out restored
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
from zipfile import BadZipFile, ZipFile
import zlib

ARCHIVE_SHA = "729b21cc77bcf63cdc54629f2c748e68cf6e274e66db0cb0873d0c3c37e79388"
PRIOR_DOI = "10.5281/zenodo.24546019"
PRIOR_SHA = "81e59d0c90f2c4849c82410ea558278bc15c6146c6abddd7f9edf5a37bf56d3f"
REVIEW_SHA = "e5b5ebcbd3a411ab0e9d220e39b368378d6aa31148f96d287cf0380c37c2e1ee"
FOLDER = "Formal_Public_Deposit_v3"
PREFIX = "OmicsCV_Pairs/"
MANIFEST = "release_manifest.json"
CHECKS = "checksums.sha256"
REPORT = "VALIDATION_REPORT.md"
PRIOR_TABLES = {f"tables/{name}.csv" for name in (
    "dataset_eligibility_flow", "dataset_method_summary", "dataset_method_uncertainty",
    "feature_stability", "human_cohort_adjudication_v2_manual", "meta_input",
    "permutation_summary",
)}
CURRENT = {
    "DATA_LICENSE", "LICENSE", "catalog/source_accession_and_license.csv",
    "schema/data_dictionary.csv", "tables/run_inventory.csv", "tables/failures.csv",
    "tables/outer_fold_diagnostics.csv", "tables/outer_fold_predictions.csv",
    "tables/subset_audit.csv",
}
DOCS = {"README.md", MANIFEST, CHECKS, REPORT}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def stream(source, dest=None):
    digest = hashlib.sha256()
    for chunk in iter(lambda: source.read(1024 * 1024), b""):
        digest.update(chunk)
        if dest is not None:
            dest.write(chunk)
    return digest.hexdigest()


def inspect_archive(archive):
    """Allow only the advertised paths, including optional directory entries."""
    names, seen = set(), set()
    dirs = {"", "tables/", "catalog/", "checkpoints/", "schema/"}
    require(sum(i.file_size for i in archive.infolist()) < 3 * 1024**3,
            "Unexpected uncompressed archive size")
    for info in archive.infolist():
        raw = info.filename
        require(raw.startswith(PREFIX) and raw == info.orig_filename, "Invalid archive path")
        name = raw[len(PREFIX):]
        require(name.casefold() not in seen, f"Duplicate archive member: {name}")
        seen.add(name.casefold())
        kind = stat.S_IFMT(info.external_attr >> 16)
        if info.is_dir():
            require(name in dirs and kind in (0, stat.S_IFDIR), "Invalid directory entry")
            continue
        checkpoint = re.fullmatch(r"checkpoints/[A-Za-z0-9][A-Za-z0-9_.-]*\.json\.gz", name)
        require(kind in (0, stat.S_IFREG) and (name in CURRENT | DOCS or checkpoint),
                f"Unexpected or unsafe member: {name}")
        if name in DOCS:
            require(info.file_size < 4 * 1024**2, f"Oversized document: {name}")
        names.add(name)
    require(CURRENT | DOCS <= names and len(names) == 1115, "Incomplete archive layout")
    return names


def read_index(archive, names):
    checks = {}
    for line in archive.read(PREFIX + CHECKS).decode("utf-8").splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  (.+)", line)
        require(match and match[2] not in checks, "Invalid or duplicate checksum entry")
        checks[match[2]] = match[1]
    require(set(checks) == names - {REPORT, CHECKS}, "Checksum coverage mismatch")
    data = archive.read(PREFIX + MANIFEST)
    require(hashlib.sha256(data).hexdigest() == checks[MANIFEST], "Manifest checksum mismatch")
    doc = json.loads(data)
    require(doc.pop("external_doi") == PRIOR_DOI and doc["table_count"] == 5
            and doc["checkpoint_count"] == 1102, "Unexpected release manifest")
    present, external = doc["payload_files"], doc.pop("external_tables")
    for rows, expected in ((present, names - DOCS), (external, PRIOR_TABLES)):
        require(len(rows) == len(expected) and {r["path"] for r in rows} == expected,
                "Unexpected or duplicate manifest paths")
    entries = {r["path"]: r for r in present + external}
    return checks, dict(doc, table_count=12, payload_files=[entries[k] for k in sorted(entries)])


def prior_stream(prior, suffix):
    matches = [i for i in prior.infolist() if i.filename.endswith("/" + suffix)]
    require(len(matches) == 1, f"Expected a unique prior file: {suffix}")
    return prior.open(matches[0])


def write_files(archive, prior, out):
    names = inspect_archive(archive)
    checked, doc = read_index(archive, names)
    root = out / FOLDER
    root.mkdir()
    for row in doc["payload_files"] + [{"path": "README.md"}, {"path": REPORT}]:
        name = row["path"]
        dest = root / name
        dest.parent.mkdir(exist_ok=True)
        compressed = name == "tables/feature_stability.csv"
        if name in PRIOR_TABLES:
            source = prior_stream(prior, FOLDER + "/" + name + (".gz" if compressed else ""))
        else:
            source = archive.open(PREFIX + name)
        with source, dest.open("xb") as target:
            if compressed:
                with gzip.GzipFile(fileobj=source) as unzipped:
                    digest = stream(unzipped, target)
            else:
                digest = stream(source, target)
        if name not in DOCS:
            require(row["sha256"] == digest and row["size_bytes"] == dest.stat().st_size,
                    f"Manifest mismatch: {name}")
        if name in PRIOR_TABLES:
            checked[name] = digest
        elif name != REPORT:
            require(checked[name] == digest, f"Checksum mismatch: {name}")
    with prior_stream(prior, "rereview/rereview_decisions.csv") as source:
        with (out / "blinded_rereview_decisions.csv").open("xb") as target:
            require(stream(source, target) == REVIEW_SHA, "Re-review checksum mismatch")
    data = (json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
    (root / MANIFEST).write_bytes(data)
    checked[MANIFEST] = hashlib.sha256(data).hexdigest()
    (root / CHECKS).write_bytes("".join(f"{checked[k]}  {k}\n" for k in sorted(checked)).encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="OmicsCV Pairs ZIP")
    parser.add_argument("--prior", required=True, type=Path, help=f"Original ZIP from {PRIOR_DOI}")
    parser.add_argument("--out", required=True, type=Path, help="New output directory")
    args = parser.parse_args()
    try:
        with args.prior.open("rb") as file, args.archive.open("rb") as current:
            require(stream(file) == PRIOR_SHA, f"Expected the original ZIP from {PRIOR_DOI}")
            require(stream(current) == ARCHIVE_SHA, "OmicsCV_Pairs.zip SHA-256 mismatch")
            with ZipFile(file) as prior, ZipFile(current) as archive:
                args.out.mkdir(mode=0o700)
                try:
                    write_files(archive, prior, args.out)
                except BaseException:
                    shutil.rmtree(args.out)
                    raise
    except (BadZipFile, OSError, EOFError, ValueError, TypeError, KeyError,
            AttributeError, RuntimeError, zlib.error) as exc:
        parser.error(str(exc))
    print(f"Restored {args.out / FOLDER} and {args.out / 'blinded_rereview_decisions.csv'}")


if __name__ == "__main__":
    main()
