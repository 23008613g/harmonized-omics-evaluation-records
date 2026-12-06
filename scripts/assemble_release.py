"""Assemble the lightweight GitHub code release that accompanies the Scientific Data record.

All source locations are explicit command-line inputs. The formal large data
deposit is intentionally outside the scope of this script.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

RELEASE_DATE = "2026-08-25"
REPOSITORY_URL = (
    "https://github.com/23008613g/harmonized-omics-evaluation-records"
)
LICENSE_NOTE = (
    "Source repository terms apply; users must verify accession-level terms "
    "before reuse."
)
REDISTRIBUTION_STATUS = (
    "Metadata link only; upstream source matrices are not redistributed."
)

FIGURE_NAMES = (
    "Scientific_Data_Figure1_data_lifecycle_v21.png",
    "Scientific_Data_Figure2_relational_schema_v21.png",
    "Scientific_Data_Figure3_record_scale_v21.png",
    "Scientific_Data_Figure4_corpus_eligibility_v21.png",
    "Scientific_Data_Figure5_task_landscape_v21.png",
    "Scientific_Data_Figure6_validation_curation_v21.png",
)


@dataclass(frozen=True)
class RecordContract:
    relative_source: str
    rows: int
    fields: int
    scope: str


CANONICAL_RECORDS = {
    "dataset_eligibility_flow.csv": RecordContract(
        "formal_qc_v4/dataset_eligibility_flow.csv",
        1_102,
        25,
        "one row per attempted dataset",
    ),
    "run_inventory.csv": RecordContract(
        "formal_tidy_v4/run_inventory.csv",
        1_102,
        33,
        "one row per attempted dataset",
    ),
    "human_cohort_adjudication_v2_manual.csv": RecordContract(
        "metadata/human_cohort_adjudication_v2_manual.csv",
        1_102,
        41,
        "one row per attempted dataset",
    ),
    "dataset_method_summary.csv": RecordContract(
        "formal_tidy_v4/dataset_method_summary.csv",
        11_957,
        21,
        "one row per dataset, method and available arm",
    ),
    "dataset_method_uncertainty.csv": RecordContract(
        "formal_tidy_v4/dataset_method_uncertainty.csv",
        5_435,
        21,
        "one row per observed-complete dataset and supervised method",
    ),
    "permutation_summary.csv": RecordContract(
        "formal_tidy_v4/permutation_summary.csv",
        32_610,
        26,
        "one row per dataset, method and permutation metric",
    ),
    "feature_stability.csv": RecordContract(
        "formal_tidy_v4/feature_stability.csv",
        5_435,
        26,
        "one row per observed-complete dataset and supervised method",
    ),
    "outer_fold_predictions.csv": RecordContract(
        "formal_tidy_v4/outer_fold_predictions.csv",
        3_327_060,
        16,
        "one row per dataset, method, arm, repeat, fold and test observation",
    ),
    "outer_fold_diagnostics.csv": RecordContract(
        "formal_tidy_v4/outer_fold_diagnostics.csv",
        178_695,
        28,
        "one row per observed outer fit",
    ),
    "failures.csv": RecordContract(
        "formal_tidy_v4/failures.csv",
        45,
        12,
        "one row per recorded failure event",
    ),
    "meta_input.csv": RecordContract(
        "meta_input_v4/meta_input.csv",
        5_430,
        50,
        "one row per analysis-eligible dataset and supervised method",
    ),
    "subset_audit.csv": RecordContract(
        "meta_analysis_v4/subset_audit.csv",
        1_086,
        26,
        "one row per analysis-eligible dataset",
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def copy_catalog(source: Path, destination: Path, expected_rows: int) -> None:
    with source.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fields = list(reader.fieldnames or ())
        rows = list(reader)
    if len(rows) != expected_rows:
        raise ValueError(
            f"{source.name}: expected {expected_rows} rows, found {len(rows)}"
        )
    if not fields:
        raise ValueError(f"{source.name}: missing CSV header")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_source_catalog(measurements: Path, destination: Path) -> None:
    with measurements.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"id", "repository", "source_url"}
        if not required <= set(reader.fieldnames or ()):
            raise ValueError("measurements file lacks accession source columns")
        source_rows = [
            {
                "dataset_id": row["id"].strip(),
                "repository": row["repository"].strip(),
                "source_url": row["source_url"].strip(),
                "license_note": LICENSE_NOTE,
                "redistribution_status": REDISTRIBUTION_STATUS,
            }
            for row in reader
        ]

    ids = [row["dataset_id"] for row in source_rows]
    if len(source_rows) != 1_102 or len(set(ids)) != 1_102 or "" in ids:
        raise ValueError("source catalog must contain 1,102 non-empty unique IDs")
    source_rows.sort(key=lambda row: row["dataset_id"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    fields = (
        "dataset_id",
        "repository",
        "source_url",
        "license_note",
        "redistribution_status",
    )
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(source_rows)


def _value_kind_flags(value: str) -> tuple[bool, bool, bool]:
    normalized = value.strip()
    is_boolean = normalized in {"True", "False", "true", "false"}
    is_integer = bool(re.fullmatch(r"[+-]?\d+", normalized))
    try:
        float(normalized)
        is_number = True
    except ValueError:
        is_number = False
    return is_boolean, is_integer, is_number


def infer_csv_schema(path: Path) -> tuple[list[dict[str, str]], int]:
    csv.field_size_limit(sys.maxsize)
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fields = list(reader.fieldnames or ())
        if not fields:
            raise ValueError(f"{path.name}: missing CSV header")
        states = {
            field: {
                "nullable": False,
                "seen": False,
                "boolean": True,
                "integer": True,
                "number": True,
            }
            for field in fields
        }
        row_count = 0
        for row in reader:
            row_count += 1
            for field in fields:
                value = row[field]
                state = states[field]
                if value == "":
                    state["nullable"] = True
                    continue
                state["seen"] = True
                is_boolean, is_integer, is_number = _value_kind_flags(value)
                state["boolean"] = state["boolean"] and is_boolean
                state["integer"] = state["integer"] and is_integer
                state["number"] = state["number"] and is_number

    schema = []
    for field in fields:
        state = states[field]
        if not state["seen"]:
            data_type = "string"
        elif state["boolean"]:
            data_type = "boolean"
        elif state["integer"]:
            data_type = "integer"
        elif state["number"]:
            data_type = "number"
        else:
            data_type = "string"
        schema.append(
            {
                "field": field,
                "type": data_type,
                "nullable": str(bool(state["nullable"])).lower(),
            }
        )
    return schema, row_count


def describe_field(field: str, data_type: str) -> str:
    descriptions = {
        "dataset_id": "Stable public dataset or task identifier used for joins.",
        "dataset": "Source dataset identifier retained from the pipeline record.",
        "source": "Short code for the upstream public repository.",
        "repository": "Short code for the upstream public repository.",
        "source_url": "HTTP(S) link to the upstream accession or source record.",
        "method": "Supervised feature-selection or reference method identifier.",
        "arm": "Evaluation arm: pre_split or fold_contained where applicable.",
        "auc": "Area under the receiver operating characteristic curve.",
        "gap": "Difference between paired pre-split and fold-contained estimates.",
        "test_index": "Row index within the hash-bound loaded dataset; not global.",
        "group_code": "Optional encoded independent-unit group for fold auditing.",
        "traceback": "Diagnostic traceback; must be sanitized before public deposit.",
    }
    if field in descriptions:
        return descriptions[field]
    if field.endswith("_sha256"):
        subject = field.removesuffix("_sha256").replace("_", " ")
        return f"SHA-256 fingerprint for {subject}."
    if field.endswith("_json"):
        return f"JSON-encoded {field.removesuffix('_json').replace('_', ' ')}."
    label = field.replace("_", " ")
    return (
        f"{label.capitalize()} field represented as {data_type} in the canonical CSV."
    )


def build_data_dictionary(canonical_root: Path, destination: Path) -> None:
    output_rows = []
    for filename, contract in CANONICAL_RECORDS.items():
        source = canonical_root / contract.relative_source
        if not source.is_file():
            raise FileNotFoundError(source)
        schema, observed_rows = infer_csv_schema(source)
        if observed_rows != contract.rows or len(schema) != contract.fields:
            raise ValueError(
                f"{filename}: expected {contract.rows}x{contract.fields}, "
                f"found {observed_rows}x{len(schema)}"
            )
        output_rows.extend(
            {
                "file": filename,
                "field": item["field"],
                "type": item["type"],
                "nullable": item["nullable"],
                "scope": contract.scope,
                "description": describe_field(item["field"], item["type"]),
            }
            for item in schema
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    fields = ("file", "field", "type", "nullable", "scope", "description")
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(output_rows)


def copy_figures(source_dir: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for name in FIGURE_NAMES:
        source = source_dir / name
        if not source.is_file():
            raise FileNotFoundError(source)
        shutil.copyfile(source, output_dir / name)


def adapt_figure_script(source: Path, destination: Path) -> None:
    text = source.read_text(encoding="utf-8")
    dependency = "import scientific_data_descriptor_content_v1 as content\n"
    if dependency not in text or "content.DATA_RECORDS" not in text:
        raise ValueError("unexpected figure-script dependency contract")
    record_lines = ",\n".join(
        f'    _DataRecord("{name}", {contract.rows})'
        for name, contract in CANONICAL_RECORDS.items()
    )
    replacement = (
        "\nclass _DataRecord(NamedTuple):\n"
        "    filename: str\n"
        "    rows: int\n\n\n"
        f"DATA_RECORDS = (\n{record_lines},\n)\n"
    )
    adapted = text.replace(
        "from typing import Protocol", "from typing import NamedTuple, Protocol"
    ).replace(dependency, replacement).replace(
        "content.DATA_RECORDS", "DATA_RECORDS"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(adapted, encoding="utf-8")


def _tracked_files(root: Path) -> list[Path]:
    excluded_parts = {
        ".eggs",
        ".git",
        ".mypy_cache",
        ".nox",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".venv",
        "__pycache__",
        "build",
        "dist",
        "htmlcov",
        "venv",
    }
    paths = [
        path
        for path in root.rglob("*")
        if path.is_file()
        and not excluded_parts.intersection(path.relative_to(root).parts)
        and not any(
            part.endswith((".egg-info", ".dist-info"))
            for part in path.relative_to(root).parts
        )
        and path.name != ".coverage"
    ]
    expected_integrity = {root / "release_manifest.json", root / "checksums.sha256"}
    return sorted(set(paths) | expected_integrity)


def _role_for(relative_path: str) -> str:
    top = relative_path.split("/", maxsplit=1)[0]
    return {
        "catalog": "dataset-level catalog",
        "analysis_ready": "dataset-level analysis-ready catalog",
        "schema": "schema documentation",
        "figures": "frozen manuscript figure",
        "src": "figure source code",
        "scripts": "release utility",
        "tests": "repository contract test",
        "data": "formal-deposit documentation",
        ".github": "continuous integration",
    }.get(top, "repository metadata")


def refresh_integrity_files(root: Path) -> None:
    manifest_path = root / "release_manifest.json"
    checksum_path = root / "checksums.sha256"
    tracked = _tracked_files(root)
    relative_paths = [path.relative_to(root).as_posix() for path in tracked]
    manifest = {
        "schema_version": "1.0",
        "release_stage": "local GitHub staging",
        "release_date": RELEASE_DATE,
        "repository_url": REPOSITORY_URL,
        "doi": "pending",
        "contributors": "pending",
        "catalog": {
            "attempted_datasets": 1_102,
            "analysis_ready_datasets": 1_086,
            "canonical_record_tables": 12,
        },
        "licenses": {
            "code": "BSD-3-Clause",
            "repository_authored_metadata": "CC-BY-4.0",
            "upstream_sources": "source repository terms apply",
        },
        "deposit": {
            "status": "pending",
            "approximate_size_gb": 2.13,
            "payload_location": "external formal repository",
        },
        "checksum_policy": "checksums.sha256 covers every file except itself",
        "files": [
            {"path": relative, "role": _role_for(relative)}
            for relative in relative_paths
        ],
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    checksum_lines = []
    for path in _tracked_files(root):
        if path == checksum_path:
            continue
        relative = path.relative_to(root).as_posix()
        checksum_lines.append(f"{sha256_file(path)}  {relative}")
    checksum_path.write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eligibility", type=Path)
    parser.add_argument("--subset-audit", type=Path)
    parser.add_argument("--measurements", type=Path)
    parser.add_argument("--canonical-root", type=Path)
    parser.add_argument("--figure-source-dir", type=Path)
    parser.add_argument("--figure-script", type=Path)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--integrity-only", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_root = args.output_root.resolve()
    if not output_root.is_dir():
        raise FileNotFoundError(output_root)
    if not args.integrity_only:
        required = {
            "eligibility": args.eligibility,
            "subset_audit": args.subset_audit,
            "measurements": args.measurements,
            "canonical_root": args.canonical_root,
            "figure_source_dir": args.figure_source_dir,
            "figure_script": args.figure_script,
        }
        missing = [name for name, value in required.items() if value is None]
        if missing:
            raise ValueError(f"missing required inputs: {', '.join(missing)}")
        copy_catalog(
            args.eligibility,
            output_root / "catalog/dataset_eligibility_flow.csv",
            1_102,
        )
        copy_catalog(
            args.subset_audit,
            output_root / "analysis_ready/subset_audit.csv",
            1_086,
        )
        build_source_catalog(
            args.measurements,
            output_root / "catalog/source_accession_and_license.csv",
        )
        build_data_dictionary(
            args.canonical_root, output_root / "schema/data_dictionary.csv"
        )
        copy_figures(args.figure_source_dir, output_root / "figures")
        adapt_figure_script(
            args.figure_script,
            output_root / "src/scientific_data_descriptor_figures_v1.py",
        )
    refresh_integrity_files(output_root)
    print(f"assembled lightweight release at {output_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
