"""Verify and extract the OmicsCV Pairs archive offline."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
from zipfile import BadZipFile, ZipFile
import zlib

ARCHIVE_SHA = "a83517d7a3b10509269be7be13d69ee03a8b3fd894ce1918ef5285340ab1a2c5"
PREFIX = "OmicsCV_Pairs/"
MANIFEST = "release_manifest.json"
CHECKS = "checksums.sha256"
REPORT = "VALIDATION_REPORT.md"
TABLES = {f"tables/{name}.csv" for name in (
    "dataset_eligibility_flow", "dataset_method_summary", "dataset_method_uncertainty",
    "failures", "feature_stability", "human_cohort_adjudication_v2_manual",
    "meta_input", "outer_fold_diagnostics", "outer_fold_predictions",
    "permutation_summary", "run_inventory", "subset_audit",
)}
DOCS = {"README.md", MANIFEST, CHECKS, REPORT}
REQUIRED = TABLES | DOCS | {
    "DATA_LICENSE", "LICENSE", "catalog/source_accession_and_license.csv",
    "schema/data_dictionary.csv",
}
CHECKPOINT_COUNT = 1102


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
        require(kind in (0, stat.S_IFREG) and (name in REQUIRED or checkpoint),
                f"Unexpected or unsafe member: {name}")
        if name in DOCS:
            require(info.file_size < 4 * 1024**2, f"Oversized document: {name}")
        names.add(name)
    require(REQUIRED <= names and len(names) == len(REQUIRED) + CHECKPOINT_COUNT,
            "Incomplete archive layout")
    return names


def read_index(archive, names):
    """Cross-check the manifest and file checksums before extracting any data."""
    checks = {}
    for line in archive.read(PREFIX + CHECKS).decode("utf-8").splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  (.+)", line)
        require(match and match[2] not in checks, "Invalid or duplicate checksum entry")
        checks[match[2]] = match[1]
    require(set(checks) == names - {REPORT, CHECKS}, "Checksum coverage mismatch")
    data = archive.read(PREFIX + MANIFEST)
    require(hashlib.sha256(data).hexdigest() == checks[MANIFEST], "Manifest checksum mismatch")
    doc = json.loads(data)
    require(doc["table_count"] == len(TABLES) and doc["checkpoint_count"] == CHECKPOINT_COUNT,
            "Unexpected release manifest")
    rows = doc["payload_files"]
    expected = names - DOCS
    require(len(rows) == len(expected) and {row["path"] for row in rows} == expected,
            "Unexpected or duplicate manifest paths")
    for row in rows:
        name = row["path"]
        require(row["size_bytes"] == archive.getinfo(PREFIX + name).file_size
                and row["sha256"] == checks[name], f"Manifest mismatch: {name}")
    return checks


def write_files(archive, out):
    names = inspect_archive(archive)
    checks = read_index(archive, names)
    root = out / PREFIX
    root.mkdir()
    for name in sorted(names):
        dest = root / name
        dest.parent.mkdir(exist_ok=True)
        with archive.open(PREFIX + name) as source, dest.open("xb") as target:
            digest = stream(source, target)
        # The archive hash also covers checksums.sha256 and VALIDATION_REPORT.md.
        if name in checks:
            require(checks[name] == digest, f"Checksum mismatch: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="OmicsCV_Pairs.zip")
    parser.add_argument("--out", required=True, type=Path, help="New output directory")
    args = parser.parse_args()
    try:
        with args.archive.open("rb") as file:
            require(stream(file) == ARCHIVE_SHA, "OmicsCV_Pairs.zip SHA-256 mismatch")
            with ZipFile(file) as archive:
                args.out.mkdir(mode=0o700)
                try:
                    write_files(archive, args.out)
                except BaseException:
                    shutil.rmtree(args.out)
                    raise
    except (BadZipFile, OSError, EOFError, ValueError, TypeError, KeyError,
            AttributeError, RuntimeError, zlib.error) as exc:
        parser.error(str(exc))
    print(f"Verified and extracted {args.out / PREFIX}")


if __name__ == "__main__":
    main()
