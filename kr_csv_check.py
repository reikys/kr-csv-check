#!/usr/bin/env python3
"""kr-csv-check: check Korean public-data CSV files locally, standard library only.

Checks: encoding (UTF-8, UTF-8 with BOM, CP949), empty or duplicate header
names, and rows whose column count differs from the header.
"""
import argparse
import codecs
import csv
import json
import sys
from collections import Counter

__version__ = "0.1.0"

EXIT_OK, EXIT_ISSUES, EXIT_CANNOT_CHECK = 0, 1, 2


def _scan(f, limit):
    """Read an already-decoded text stream and collect issues."""
    reader = csv.reader(f, strict=True)
    header = None
    issues, counts = [], Counter()
    rows = blank = 0

    def add(kind, line, message):
        counts[kind] += 1
        if len(issues) < limit:
            issues.append({"type": kind, "line": line, "message": message})

    start = 1
    try:
        for row in reader:
            line, start = start, reader.line_num + 1
            if not row:  # an empty line; csv yields [] for it
                blank += 1
                continue
            if header is None:
                header = row
                seen = {}
                for i, name in enumerate(row, 1):
                    key = name.strip()
                    if not key:
                        add("empty_header", line, f"column {i} has no name")
                    elif key in seen:
                        add("duplicate_header", line,
                            f"column {i} '{key}' repeats column {seen[key]}")
                    else:
                        seen[key] = i
                continue
            rows += 1
            if len(row) != len(header):
                add("column_count", line,
                    f"expected {len(header)} columns, found {len(row)}")
    except csv.Error as e:
        raise csv.Error(f"CSV syntax error near line {reader.line_num}: {e}") from e
    if header is None:
        add("empty_file", 1, "no header row")
    return {
        "columns": len(header or []),
        "rows": rows,
        "blank_lines": blank,
        "issue_counts": dict(counts),
        "issues": issues,
    }


def check(path, limit=20):
    """Return a report dict for one file. A report with "error" could not be checked."""
    report = {"file": path, "encoding": None}
    try:
        with open(path, "rb") as f:
            head = f.read(4)
    except OSError as e:
        report["error"] = f"cannot open file: {e.strerror}"
        return report
    if head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        report["error"] = "UTF-16/UTF-32 is not supported; save the file as UTF-8 or CP949"
        return report

    if head.startswith(codecs.BOM_UTF8):
        candidates = [("utf-8-sig", "utf-8-bom")]
    else:
        candidates = [("utf-8", "utf-8"), ("cp949", "cp949")]
    for codec, label in candidates:
        try:
            # Streamed, so a decode error late in a big file restarts with the next codec.
            with open(path, encoding=codec, newline="") as f:
                result = _scan(f, limit)
        except UnicodeDecodeError:
            continue
        except csv.Error as e:
            report.update(encoding=label, error=str(e))
            return report
        report["encoding"] = label
        report.update(result)
        return report
    names = " or ".join(label for _, label in candidates)
    report["error"] = f"cannot decode as {names}"
    return report


def exit_code(report):
    if "error" in report:
        return EXIT_CANNOT_CHECK
    return EXIT_ISSUES if report["issue_counts"] else EXIT_OK


def format_text(report):
    if "error" in report:
        return f"{report['file']}: ERROR: {report['error']}"
    total = sum(report["issue_counts"].values())
    status = "OK" if not total else f"{total} issue(s)"
    lines = [f"{report['file']}: {status} (encoding {report['encoding']}, "
             f"{report['columns']} columns, {report['rows']} data rows)"]
    lines += [f"  line {i['line']}: [{i['type']}] {i['message']}" for i in report["issues"]]
    hidden = total - len(report["issues"])
    if hidden:
        lines.append(f"  ... {hidden} more not shown (use --limit to show more)")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="kr-csv-check",
        description="Check Korean public-data CSV files: encoding, headers, column counts.",
        epilog="Exit codes: 0 no issues, 1 issues found, 2 usage error or file could not be checked.",
    )
    parser.add_argument("files", nargs="+", metavar="FILE", help="CSV file(s) to check")
    parser.add_argument("--json", action="store_true", help="print a JSON report to stdout")
    parser.add_argument("--limit", type=int, default=20,
                        help="max issues listed per file; counts stay complete (default 20)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    reports = [check(path, args.limit) for path in args.files]
    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        for report in reports:
            print(format_text(report))
    return max(exit_code(r) for r in reports)


if __name__ == "__main__":
    sys.exit(main())
