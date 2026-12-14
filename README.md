# kr-csv-check

[English](README.en.md)

공공데이터 CSV 파일을 내 컴퓨터에서 바로 점검하는 작은 명령줄 도구입니다. Python 표준 라이브러리만 쓰므로 따로 설치할 패키지가 없고, 파일을 밖으로 보내지 않습니다.

## 점검 항목

- **인코딩 판독**: UTF-8, BOM이 붙은 UTF-8, CP949(EUC-KR 포함)를 구분해 알려 줍니다. BOM은 파일 맨 앞에 붙는 3바이트 표시이며, 이 도구는 BOM을 첫 열 이름에 섞지 않고 처리합니다.
- **헤더 점검**: 이름이 비어 있는 열과 이름이 겹치는 열을 찾습니다. 앞뒤 공백은 지우고 비교하므로 `수량`과 ` 수량 `도 중복으로 봅니다.
- **열 개수 점검**: 헤더와 열 개수가 다른 행을 줄 번호와 함께 알려 줍니다. 큰따옴표로 감싼 값 안의 쉼표나 줄바꿈은 정상으로 처리합니다.
- **CSV 문법 오류**: 닫히지 않은 따옴표처럼 읽을 수 없는 부분이 있으면 그 위치를 알려 줍니다.

빈 줄은 문제로 보지 않고 개수만 셉니다(`blank_lines`).

## 사용법

Python 3.9 이상이 필요합니다.

```sh
python3 kr_csv_check.py 파일.csv [파일2.csv ...]
python3 kr_csv_check.py --json 파일.csv > report.json
python3 kr_csv_check.py --limit 100 파일.csv
```

| 옵션 | 뜻 |
| --- | --- |
| `--json` | 사람이 읽는 글 대신 JSON 보고서만 표준 출력으로 냅니다. |
| `--limit N` | 파일마다 자세히 보여 줄 문제 수입니다(기본 20). 문제 수 합계는 항상 전부 셉니다. |
| `--version` | 버전을 보여 줍니다. |

### 실행 예

아래는 `examples/`의 합성 예제 파일을 실제로 실행한 결과입니다.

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

점검할 수 없는 파일의 보고서에는 `error` 항목이 들어갑니다. 문제 종류(`type`)는 `empty_header`, `duplicate_header`, `column_count`, `empty_file` 네 가지입니다. 출력 문구는 영어로 나옵니다.

## 종료 코드

| 코드 | 뜻 |
| --- | --- |
| `0` | 모든 파일에 문제가 없습니다. |
| `1` | 문제가 하나 이상 있습니다. |
| `2` | 사용법이 틀렸거나 점검할 수 없는 파일이 있습니다(파일 없음, 인코딩 판독 실패, UTF-16, CSV 문법 오류). |

여러 파일을 함께 점검하면 그중 가장 큰 코드로 끝납니다.

## 한계

- 구분자는 쉼표(`,`)만 지원합니다. 탭으로 구분한 파일은 점검하지 않습니다.
- UTF-16과 UTF-32 파일은 점검하지 않고 코드 `2`로 끝냅니다. 엑셀의 "유니코드 텍스트" 저장 형식이 여기에 해당합니다.
- 인코딩은 추정입니다. UTF-8로 읽히면 UTF-8로, 아니면 CP949로 봅니다. 그래서 일부가 깨진 UTF-8 파일이나 다른 인코딩 파일을 CP949로 잘못 판단할 수 있습니다.
- 한 파일 안에 UTF-8과 CP949가 섞여 있으면 구분하지 못합니다.
- 값의 내용(날짜 형식, 숫자 범위, 개인정보 포함 여부 등)은 보지 않습니다.
- 값 하나가 Python `csv` 기본 한도(131,072자)보다 길면 CSV 문법 오류로 보고합니다.

## 테스트

```sh
python3 -m unittest discover -s tests -v
```

## 예제 데이터

`examples/`의 파일은 모두 이 도구를 설명하려고 만든 합성 데이터입니다. 실제 시설, 기관, 사람과 관계가 없습니다.

## 라이선스

MIT. 자세한 내용은 `LICENSE` 파일을 보세요.
