import argparse
import difflib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
APPID_FILENAME = re.compile(r"appID_(\d+)\.json")
FIELD_SINGULAR = {"categories": "category", "genres": "genre"}
SOURCES = {
    "appdetails": "https://store.steampowered.com/api/appdetails?appids={app_id}",
    "steamspy": "https://steamspy.com/api.php?request=all",
    "aggregation_tool": "https://github.com/woctezuma/steam-api",
}
KNOWN_LIMITATIONS = [
    "The original download timestamps were not preserved; data_retrieved_at is null and generated_at only records manifest generation.",
    "Source values and JSON types are preserved, including numeric category IDs and string genre IDs in appdetails records.",
    "The successful and faulty appID lists are download logs, not mutually exclusive or complete indexes of appdetails files.",
    "Some source records have non-object values, appID mismatches, or references missing from the label mappings; validation_issues records their counts.",
]
ISSUE_CODES = (
    "invalid_appid_entries",
    "duplicate_successful_appids",
    "duplicate_faulty_appids",
    "successful_faulty_overlap",
    "invalid_appdetails_filename",
    "invalid_appdetails_json",
    "invalid_appdetails_record",
    "appdetails_appid_mismatch",
    "appdetails_not_in_successful",
    "successful_without_appdetails",
    "invalid_category_entries",
    "invalid_genre_entries",
    "unknown_category_references",
    "unknown_genre_references",
    "invalid_steamspy_record",
    "steamspy_appid_mismatch",
)


def load_json(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def record_issue(report, code, count=1, sample=""):
    if count <= 0:
        return
    report["issues"][code] += count
    if sample:
        report["samples"].setdefault(code, sample)


def load_mapping(path):
    mapping = load_json(path)
    if not isinstance(mapping, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return mapping


def load_appids(path, duplicate_code, report):
    entries = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    invalid = [entry for entry in entries if not entry.isdigit()]
    record_issue(
        report,
        "invalid_appid_entries",
        len(invalid),
        f"{path.name}: {invalid[0]!r}" if invalid else "",
    )
    unique_entries = set(entries)
    duplicate_count = len(entries) - len(unique_entries)
    record_issue(
        report,
        duplicate_code,
        duplicate_count,
        f"{path.name} contains repeated entries" if duplicate_count else "",
    )
    valid = {entry for entry in entries if entry.isdigit()}
    return entries, valid, len(valid)


def check_appdetails_field(record, field, mapping, display_path, report):
    invalid_code = f"invalid_{FIELD_SINGULAR[field]}_entries"
    unknown_code = f"unknown_{FIELD_SINGULAR[field]}_references"
    values = record.get(field, [])
    if not isinstance(values, list):
        record_issue(report, invalid_code, sample=f"{display_path}: {field} is not a list")
        return
    for item in values:
        if not isinstance(item, dict) or "id" not in item:
            record_issue(report, invalid_code, sample=f"{display_path}: {item!r}")
            continue
        reference = item["id"]
        if isinstance(reference, bool) or not isinstance(reference, (str, int)):
            record_issue(report, invalid_code, sample=f"{display_path}: {reference!r}")
            continue
        if str(reference) not in mapping:
            record_issue(
                report,
                unknown_code,
                sample=f"{display_path}: {field} ID {reference!r}",
            )


def check_steamspy_field(record, field, mapping, appid, report):
    invalid_code = f"invalid_{FIELD_SINGULAR[field]}_entries"
    unknown_code = f"unknown_{FIELD_SINGULAR[field]}_references"
    values = record.get(field, [])
    if not isinstance(values, list):
        record_issue(report, invalid_code, sample=f"steamspy.json appID {appid}: {field} is not a list")
        return
    for reference in values:
        if isinstance(reference, bool) or not isinstance(reference, (str, int)):
            record_issue(report, invalid_code, sample=f"steamspy.json appID {appid}: {reference!r}")
            continue
        if str(reference) not in mapping:
            record_issue(
                report,
                unknown_code,
                sample=f"steamspy.json appID {appid}: {field} ID {reference!r}",
            )


def inspect_dataset(root):
    root = Path(root)
    report = {
        "counts": Counter(),
        "issues": Counter({code: 0 for code in ISSUE_CODES}),
        "samples": {},
    }
    counts = report["counts"]
    categories = load_mapping(root / "categories.json")
    genres = load_mapping(root / "genres.json")
    counts["category_labels"] = len(categories)
    counts["genre_labels"] = len(genres)

    successful_entries, successful, successful_unique = load_appids(
        root / "successful_appIDs.txt", "duplicate_successful_appids", report
    )
    faulty_entries, faulty, faulty_unique = load_appids(
        root / "faulty_appIDs.txt", "duplicate_faulty_appids", report
    )
    counts["successful_appid_entries"] = len(successful_entries)
    counts["successful_unique_appids"] = successful_unique
    counts["faulty_appid_entries"] = len(faulty_entries)
    counts["faulty_unique_appids"] = faulty_unique

    overlap = successful & faulty
    record_issue(
        report,
        "successful_faulty_overlap",
        len(overlap),
        f"appID {min(overlap, key=int)}" if overlap else "",
    )

    file_ids = set()
    for path in sorted((root / "appdetails").iterdir()):
        if not path.is_file():
            continue
        counts["appdetails_files"] += 1
        display_path = f"appdetails/{path.name}"
        match = APPID_FILENAME.fullmatch(path.name)
        if not match:
            record_issue(report, "invalid_appdetails_filename", sample=display_path)
            continue
        appid = match.group(1)
        file_ids.add(appid)
        try:
            record = load_json(path)
        except (UnicodeError, json.JSONDecodeError) as error:
            record_issue(report, "invalid_appdetails_json", sample=f"{display_path}: {error}")
            continue
        if not isinstance(record, dict):
            record_issue(
                report,
                "invalid_appdetails_record",
                sample=f"{display_path}: expected an object, found {type(record).__name__}",
            )
            continue
        if str(record.get("steam_appid")) != appid:
            record_issue(
                report,
                "appdetails_appid_mismatch",
                sample=f"{display_path}: found steam_appid {record.get('steam_appid')!r}",
            )
        check_appdetails_field(record, "categories", categories, display_path, report)
        check_appdetails_field(record, "genres", genres, display_path, report)

    extra_files = file_ids - successful
    missing_files = successful - file_ids
    record_issue(
        report,
        "appdetails_not_in_successful",
        len(extra_files),
        f"appID {min(extra_files, key=int)}" if extra_files else "",
    )
    record_issue(
        report,
        "successful_without_appdetails",
        len(missing_files),
        f"appID {min(missing_files, key=int)}" if missing_files else "",
    )

    steamspy = load_json(root / "steamspy.json")
    if not isinstance(steamspy, dict):
        raise ValueError("steamspy.json must contain a JSON object")
    counts["steamspy_records"] = len(steamspy)
    for appid, record in steamspy.items():
        if not isinstance(record, dict):
            record_issue(
                report,
                "invalid_steamspy_record",
                sample=f"steamspy.json appID {appid}: expected an object",
            )
            continue
        if str(record.get("steam_appid")) != str(appid):
            record_issue(
                report,
                "steamspy_appid_mismatch",
                sample=f"steamspy.json appID {appid}: found {record.get('steam_appid')!r}",
            )
        check_steamspy_field(record, "categories", categories, appid, report)
        check_steamspy_field(record, "genres", genres, appid, report)

    return report


def build_manifest(report, generated_at):
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at,
        "data_retrieved_at": None,
        "sources": SOURCES,
        "counts": dict(sorted(report["counts"].items())),
        "validation_issues": {
            code: report["issues"][code] for code in ISSUE_CODES
        },
        "known_limitations": KNOWN_LIMITATIONS,
    }


def manifest_diff(existing, report):
    if not isinstance(existing, dict) or not isinstance(existing.get("generated_at"), str):
        return "manifest.json must be an object with a string generated_at\n"
    expected = build_manifest(report, existing["generated_at"])
    if existing == expected:
        return ""
    existing_text = json.dumps(existing, indent=2, ensure_ascii=False) + "\n"
    expected_text = json.dumps(expected, indent=2, ensure_ascii=False) + "\n"
    return "".join(
        difflib.unified_diff(
            existing_text.splitlines(keepends=True),
            expected_text.splitlines(keepends=True),
            fromfile="manifest.json",
            tofile="expected manifest.json",
        )
    )


def print_report(report):
    counts = report["counts"]
    print(
        f"Checked {counts['appdetails_files']} appdetails files and "
        f"{counts['steamspy_records']} steamspy records."
    )
    for code in ISSUE_CODES:
        count = report["issues"][code]
        if not count:
            continue
        sample = report["samples"].get(code, "")
        suffix = f"; example: {sample}" if sample else ""
        print(f"WARNING {code}: {count}{suffix}")
    print(f"Data warnings: {sum(report['issues'].values())}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate Steam API data and its snapshot manifest."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="repository root (defaults to the script directory)",
    )
    parser.add_argument(
        "--write-manifest",
        action="store_true",
        help="regenerate manifest.json from the current data",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="return a failing status when data warnings are present",
    )
    args = parser.parse_args(argv)

    try:
        report = inspect_dataset(args.root)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    print_report(report)
    manifest_path = args.root / "manifest.json"
    if args.write_manifest:
        generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
            "+00:00", "Z"
        )
        manifest = build_manifest(report, generated_at)
        try:
            manifest_path.write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 2
        print(f"Wrote {manifest_path}")
    else:
        try:
            existing = load_json(manifest_path)
        except (OSError, UnicodeError, ValueError) as error:
            print(
                f"ERROR: cannot read {manifest_path}: {error}; "
                "run validate_data.py --write-manifest",
                file=sys.stderr,
            )
            return 2
        difference = manifest_diff(existing, report)
        if difference:
            print(
                "ERROR: manifest.json is stale; run validate_data.py --write-manifest",
                file=sys.stderr,
            )
            print(difference, file=sys.stderr, end="")
            return 1
        print("Manifest: up to date")

    if args.strict and sum(report["issues"].values()):
        print("ERROR: strict mode found data warnings", file=sys.stderr)
        return 1
    if sum(report["issues"].values()):
        print("Data warnings are non-fatal unless --strict is used.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
