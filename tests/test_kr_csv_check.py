import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import kr_csv_check as k  # noqa: E402

HEADER = "시설명,구분,연도,수량\r\n"


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, data, name="t.csv"):
        path = os.path.join(self.tmp.name, name)
        Path(path).write_bytes(data)
        return path

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = k.main(list(argv))
        return code, out.getvalue()

    def test_utf8_bom_header_has_no_bom_char(self):
        path = self.write(b"\xef\xbb\xbf" + (HEADER + "A,b,2024,1\r\n").encode("utf-8"))
        r = k.check(path)
        self.assertEqual(r["encoding"], "utf-8-bom")
        self.assertEqual(r["issue_counts"], {})
        self.assertEqual((r["columns"], r["rows"]), (4, 1))
        self.assertEqual(k.exit_code(r), 0)

    def test_cp949_is_detected(self):
        data = (HEADER + "예시시설,체육,2024,1\r\n").encode("cp949")
        with self.assertRaises(UnicodeDecodeError):
            data.decode("utf-8")
        r = k.check(self.write(data))
        self.assertEqual(r["encoding"], "cp949")
        self.assertEqual((r["columns"], r["rows"], r["issue_counts"]), (4, 1, {}))

    def test_cp949_after_long_ascii_prefix_restarts_cleanly(self):
        # The first non-ASCII byte sits far past the first read chunk.
        text = HEADER + "a,b,2024,1\r\n" * 5000 + "가,b,2024,1,9\r\n"
        r = k.check(self.write(text.encode("cp949")))
        self.assertEqual(r["encoding"], "cp949")
        self.assertEqual(r["rows"], 5001)
        self.assertEqual(r["issue_counts"], {"column_count": 1})
        self.assertEqual(r["issues"][0]["line"], 5002)

    def test_plain_utf8(self):
        r = k.check(self.write((HEADER + "가,b,2024,1\n").encode("utf-8")))
        self.assertEqual(r["encoding"], "utf-8")

    def test_ascii_only_is_reported_as_utf8(self):
        r = k.check(self.write(b"id,name\r\n1,x\r\n"))
        self.assertEqual(r["encoding"], "utf-8")

    def test_bom_does_not_hide_duplicate_first_header(self):
        r = k.check(self.write(b"\xef\xbb\xbf" + "시설명,시설명\r\n".encode("utf-8")))
        self.assertEqual(r["issue_counts"], {"duplicate_header": 1})

    def test_multiline_record_reports_its_first_line(self):
        text = HEADER + '"여러\r\n줄",b,2024\r\n'
        r = k.check(self.write(text.encode("utf-8")))
        self.assertEqual(r["issues"][0]["line"], 2)

    def test_column_count_mismatch_lines(self):
        text = HEADER + "a,b,2024,1\r\n" + "a,b,2024,1,9\r\n" + "a,b,2024,1\r\n" + "a,b\r\n"
        r = k.check(self.write(text.encode("utf-8")))
        self.assertEqual(r["issue_counts"], {"column_count": 2})
        self.assertEqual([i["line"] for i in r["issues"]], [3, 5])
        self.assertIn("expected 4 columns, found 5", r["issues"][0]["message"])
        self.assertEqual(k.exit_code(r), 1)

    def test_quoted_comma_and_newline_are_not_mismatches(self):
        text = HEADER + '"a, 별관",b,2024,1\r\n"여러\r\n줄",b,2024,1\r\n' + "a,b,2024\r\n"
        r = k.check(self.write(text.encode("utf-8")))
        self.assertEqual(r["rows"], 3)
        self.assertEqual(r["issue_counts"], {"column_count": 1})
        self.assertEqual(r["issues"][0]["line"], 5)  # the line after the 2-line record

    def test_blank_lines_are_counted_not_flagged(self):
        text = HEADER + "a,b,2024,1\r\n\r\na,b,2024,1\r\n\r\n"
        r = k.check(self.write(text.encode("utf-8")))
        self.assertEqual((r["rows"], r["blank_lines"], r["issue_counts"]), (2, 2, {}))

    def test_empty_and_duplicate_headers(self):
        r = k.check(self.write("시설명,,수량, 수량 ,시설명\r\n".encode("utf-8")))
        self.assertEqual(r["issue_counts"], {"empty_header": 1, "duplicate_header": 2})
        messages = [i["message"] for i in r["issues"]]
        self.assertIn("column 2 has no name", messages)
        self.assertIn("column 4 '수량' repeats column 3", messages)
        self.assertIn("column 5 '시설명' repeats column 1", messages)

    def test_empty_file(self):
        r = k.check(self.write(b""))
        self.assertEqual(r["issue_counts"], {"empty_file": 1})
        self.assertEqual(k.exit_code(r), 1)

    def test_undecodable_bytes(self):
        r = k.check(self.write(b"a,b\r\n\xff\xff,1\r\n"))
        self.assertIn("cannot decode", r["error"])
        self.assertEqual(k.exit_code(r), 2)

    def test_bad_bytes_after_utf8_bom_do_not_fall_back(self):
        r = k.check(self.write(b"\xef\xbb\xbfa,b\r\n" + "가,1\r\n".encode("cp949")))
        self.assertEqual(r["error"], "cannot decode as utf-8-bom")

    def test_utf16_is_rejected(self):
        r = k.check(self.write("a,b\r\n".encode("utf-16")))
        self.assertIn("UTF-16", r["error"])
        self.assertEqual(k.exit_code(r), 2)

    def test_csv_syntax_error(self):
        r = k.check(self.write(b'a,b\r\n"x,1\r\n'))
        self.assertIn("CSV syntax error", r["error"])
        self.assertEqual(k.exit_code(r), 2)

    def test_missing_file(self):
        r = k.check(os.path.join(self.tmp.name, "none.csv"))
        self.assertIn("cannot open file", r["error"])

    def test_limit_keeps_counts_complete(self):
        text = HEADER + "a,b\r\n" * 30
        r = k.check(self.write(text.encode("utf-8")), limit=5)
        self.assertEqual(len(r["issues"]), 5)
        self.assertEqual(r["issue_counts"], {"column_count": 30})
        self.assertIn("25 more not shown", k.format_text(r))

    def test_main_json_and_worst_exit_code(self):
        good = self.write((HEADER + "a,b,2024,1\r\n").encode("utf-8"), "good.csv")
        bad = self.write("수량,수량\r\na\r\n".encode("utf-8"), "bad.csv")
        code, out = self.run_main("--json", bad, good)
        self.assertEqual(code, 1)
        reports = json.loads(out)
        self.assertEqual([r["encoding"] for r in reports], ["utf-8", "utf-8"])
        self.assertEqual(reports[0]["issue_counts"], {"duplicate_header": 1, "column_count": 1})
        self.assertIn("'수량' repeats", out)  # Korean is kept as-is, not \u-escaped
        code, _ = self.run_main(good, os.path.join(self.tmp.name, "none.csv"))
        self.assertEqual(code, 2)
        code, out = self.run_main(good)
        self.assertEqual(code, 0)
        self.assertIn(": OK (encoding utf-8, 4 columns, 1 data rows)", out)

    def test_examples_and_cli(self):
        expected = {"ok_utf8_bom.csv": 0, "ok_cp949.csv": 0,
                    "bad_columns.csv": 1, "bad_header.csv": 1}
        for name, code in expected.items():
            with self.subTest(name=name):
                proc = subprocess.run(
                    [sys.executable, str(ROOT / "kr_csv_check.py"), str(ROOT / "examples" / name)],
                    capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        proc = subprocess.run([sys.executable, str(ROOT / "kr_csv_check.py")],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)  # usage error from argparse


if __name__ == "__main__":
    unittest.main()
