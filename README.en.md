# kr-csv-check

[한국어](README.md)

A small command-line tool that checks Korean public-data CSV files on your own machine. It uses only the Python standard library, so there is nothing to install, and it never sends your files anywhere.

## What it checks

- **Encoding**: tells UTF-8, UTF-8 with BOM, and CP949 (which covers EUC-KR) apart. A BOM is a 3-byte marker at the start of a file; the tool keeps it out of the first column name.
- **Header**: finds columns with an empty name and columns whose names repeat. Names are compared after trimming spaces, so `수량` and ` 수량 ` count as duplicates.
- **Column count**: reports rows whose column count differs from the header, with line numbers. Commas and line breaks inside double-quoted values are handled correctly.
- **CSV syntax**: reports where the file stops being readable CSV, for example at an unclosed quote.

Blank lines are not treated as problems; they are only counted (`blank_lines`).

## Usage

Requires Python 3.9 or later.

```sh
python3 kr_csv_check.py data.csv [more.csv ...]
python3 kr_csv_check.py --json data.csv > report.json
python3 kr_csv_check.py --limit 100 data.csv
```

| Option | Meaning |
| --- | --- |
| `--json` | Print only a JSON report to stdout instead of text. |
| `--limit N` | Maximum issues listed per file (default 20). Issue totals are always complete. |
| `--version` | Show the version. |

### Example run

Real output from running the tool on the synthetic files in `examples/`:

```text
$ python3 kr_csv_check.py examples/*.csv
examples/bad_columns.csv: 2 issue(s) (encoding utf-8, 4 columns, 3 data rows)
  line 3: [column_count] expected 4 columns, found 5
  line 4: [column_count] expected 4 columns, found 3
examples/bad_header.csv: 2 issue(s) (encoding utf-8, 5 columns, 1 data rows)
  line 1: [empty_header] column 3 has no name
  line 1: [duplicate_header] column 5 '수량' repeats column 4
examples/ok_cp949.csv: OK (encoding cp949, 4 columns, 3 data rows)
examples/ok_utf8_bom.csv: OK (encoding utf-8-bom, 4 columns, 3 data rows)
```

```text
$ python3 kr_csv_check.py --json examples/bad_columns.csv
[
  {
    "file": "examples/bad_columns.csv",
    "encoding": "utf-8",
    "columns": 4,
    "rows": 3,
    "blank_lines": 0,
    "issue_counts": {
      "column_count": 2
    },
    "issues": [
      {
        "type": "column_count",
        "line": 3,
        "message": "expected 4 columns, found 5"
      },
      {
        "type": "column_count",
        "line": 4,
        "message": "expected 4 columns, found 3"
      }
    ]
  }
]
```

A file that could not be checked gets an `error` field instead. Issue `type` is one of `empty_header`, `duplicate_header`, `column_count`, `empty_file`.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | No issues in any file. |
| `1` | At least one issue found. |
| `2` | Usage error, or a file could not be checked (missing file, unknown encoding, UTF-16, CSV syntax error). |

With several files, the tool exits with the highest code among them.

## Limits

- Comma (`,`) delimiter only; tab-separated files are not checked.
- UTF-16 and UTF-32 files are rejected with code `2`. Excel's "Unicode Text" export is one of these.
- The encoding is a guess: UTF-8 if the file decodes as UTF-8, otherwise CP949. A partly corrupted UTF-8 file or a file in another encoding can be misreported as CP949.
- A file that mixes UTF-8 and CP949 is not detected as mixed.
- Cell contents (date formats, number ranges, personal data) are not checked.
- A single value longer than Python's default `csv` field limit (131,072 characters) is reported as a CSV syntax error.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Example data

Every file in `examples/` is synthetic data made to demonstrate the tool. It does not describe any real facility, organization or person.

## License

MIT. See the `LICENSE` file.
