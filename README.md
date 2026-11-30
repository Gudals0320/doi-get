# doi-get

DOI 하나를 넣으면 한양대학교 기관 인증(서울 백남학술정보관 → ERICA학술정보관)으로 논문 PDF에 닿는지 확인하는 명령줄 도구.

- DOI를 Crossref에서 찾아 출판사·저널·제목을 알아낸다.
- Unpaywall에 공개 버전이 있으면 로그인 없이 그 주소를 알려 준다.
- 없으면 도서관에 로그인하고 OpenAthens 학외접속으로 출판사 페이지를 열어 PDF 주소를 찾는다. 서울에서 구독하지 않으면 ERICA로 한 번 더 시도한다.
- 결과를 판정 코드 하나와 PDF 주소로 낸다.

v0는 **PDF 파일을 저장하지 않는다.** 판정과 PDF 주소까지만 낸다(PDF 주소가 실제로 PDF를 주는지는 앞부분만 받아 확인하고 버린다). 파일 저장은 v1에서 붙인다.

## 설치

Python 3.11 이상이 필요하다. 둘 중 하나로 설치한다.

```
uv tool install doi-get --with-executables-from playwright
playwright install chromium
```

```
pipx install doi-get --include-deps
playwright install chromium
```

출판사 페이지는 Playwright가 띄우는 Chromium으로 연다. 패키지에 브라우저가 들어 있지 않아 위 둘째 줄로 한 번 받아야 한다.

`uv tool install doi-get`이나 `pipx install doi-get`처럼 덧붙임 없이 설치하면 `playwright` 명령이 PATH에 생기지 않는다. 이때는 브라우저가 필요한 순간 doi-get이 `ERROR`와 함께 그 설치 환경의 파이썬으로 칠 명령을 그대로 알려 준다. 예(Windows, uv tool):

```
[ERROR] 오류가 났습니다: 브라우저(Chromium)가 설치돼 있지 않습니다. 이 명령을 한 번 실행하세요: C:\Users\<사용자>\AppData\Roaming\uv\tools\doi-get\Scripts\python.exe -m playwright install chromium
```

## 처음 쓰는 법

```
doi-get vault set          # 한양대 도서관 아이디·비밀번호를 OS 보안 저장소에 넣는다(비밀번호는 화면에 보이지 않음)
doi-get login --check      # 로그인되는지 확인하고 세션을 저장한다
doi-get 10.1038/nature14539
```

오픈 액세스 확인을 쓰려면 설정 파일에 `unpaywall_email`을 넣는다(아래 "설정 파일"). 넣지 않으면 오픈 액세스 확인을 건너뛰고 바로 캠퍼스로 시도한다.

## 명령

```
doi-get <DOI|doi.org URL> [--campus seoul|erica|auto] [--json] [--verbose]
doi-get login --check
doi-get vault set|clear
```

| 명령·선택 | 뜻 |
|---|---|
| `<DOI>` | `10.1038/nature14539` 같은 DOI 또는 `https://doi.org/...` 주소 |
| `--campus auto` | 기본값. 설정의 순서(기본 서울 → ERICA)대로 시도한다. 앞 캠퍼스가 `NOT_SUBSCRIBED`일 때만 다음으로 넘어간다 |
| `--campus seoul`, `--campus erica` | 그 캠퍼스 하나만 시도한다 |
| `--json` | 판정 결과를 JSON으로 낸다 |
| `-v`, `--verbose` | 자세한 로그를 표준 오류로 내고, 시도한 경로를 늘 보인다 |
| `--version` | 판 번호 |
| `login --check` | 자격증명이 어디서 오는지, 저장한 세션이 살아 있는지 보이고, 없거나 만료됐으면 한 번 로그인해 세션을 저장한다 |
| `vault set` | 자격증명을 OS 보안 저장소에 넣는다. 저장해 둔 세션은 지운다 |
| `vault clear` | 보안 저장소의 자격증명과 저장한 세션을 지운다 |

## 판정 코드

| 코드 | 뜻 | 함께 보이는 것 |
|---|---|---|
| `OK` | PDF 접근 성공 | 어느 캠퍼스를 통했는지와 PDF 주소 |
| `OPEN_ACCESS` | 인증 없이 받을 수 있음 | 공개 PDF 주소 |
| `NOT_SUBSCRIBED` | 서울과 ERICA 모두 구독하지 않거나 해당 연도가 구독 범위 밖 | 출판사·저널 이름, 시도한 경로, 대안(원문복사서비스, 저자 요청, 오픈 액세스 버전) |
| `AUTH_FAILED` | 로그인 실패(비밀번호 오류, 계정 잠금, 2단계 인증 요구) | 원인과 `doi-get vault set` 안내 |
| `BLOCKED` | 봇 차단, 캡차, 출판사의 비정상 접근 차단 | 잠시 뒤 다시 시도, 되풀이되면 브라우저에서 직접 받기 |
| `NOT_FOUND` | DOI가 없거나 PDF 위치를 찾지 못함 | DOI 확인, 지원하지 않는 출판사일 수 있음 |
| `ERROR` | 네트워크 오류, 설정 파일 오류, 브라우저 미설치 등 | 원인. 자세한 내용은 `--verbose` 로그 |

`AUTH_FAILED`·`BLOCKED`·`NOT_FOUND`·`ERROR`는 다음 캠퍼스로 넘어가지 않고 바로 알린다. 틀린 비밀번호로 다시 로그인하지 않는다(도서관 계정은 다섯 번 틀리면 10분 동안 잠긴다).

## 종료 코드

| 코드 | 언제 |
|---|---|
| 0 | `OK`, `OPEN_ACCESS` |
| 1 | 그 밖의 판정 |
| 2 | 잘못된 사용법(인자 오류) |

## 출력

사람이 읽는 출력:

```
$ doi-get 10.1371/journal.pone.0000308
[OPEN_ACCESS] 인증 없이 받을 수 있는 공개 PDF가 있습니다.
DOI: 10.1371/journal.pone.0000308
제목: Sharing Detailed Research Data Is Associated with Increased Citation Rate
출판사: Public Library of Science (PLoS)
저널: PLoS ONE
PDF: https://pmc.ncbi.nlm.nih.gov/articles/PMC1817752/pdf/
```

`--json`은 키 열 개를 늘 같은 순서로 낸다. 없는 값은 `null`이나 빈 목록이다. 아래는 서울에서는 구독 권유 화면이 나오고 ERICA로 된 경우의 꼴이다.

```json
{
  "code": "OK",
  "doi": "10.1038/nature14539",
  "campus": "erica",
  "pdf_url": "https://www.nature.com/articles/nature14539.pdf",
  "publisher": "Springer Science and Business Media LLC",
  "journal": "Nature",
  "title": "Deep learning",
  "reason": null,
  "attempts": [
    {
      "campus": "seoul",
      "code": "NOT_SUBSCRIBED",
      "reason": "구매·구독 권유 화면('buy this article')",
      "url": "https://www.nature.com/articles/nature14539"
    },
    {
      "campus": "erica",
      "code": "OK",
      "reason": null,
      "url": "https://www.nature.com/articles/nature14539"
    }
  ],
  "alternatives": []
}
```

| 키 | 뜻 |
|---|---|
| `code` | 판정 코드 |
| `doi` | 정리한 DOI |
| `campus` | `OK`일 때 통한 캠퍼스(`seoul`, `erica`) |
| `pdf_url` | `OK`·`OPEN_ACCESS`일 때 PDF 주소 |
| `publisher`, `journal`, `title` | Crossref에서 가져온 값 |
| `reason` | 판정 이유 |
| `attempts` | 캠퍼스별 시도(`campus`, `code`, `reason`, `url`) |
| `alternatives` | `NOT_SUBSCRIBED`일 때 대안 |

## 설정 파일

자리: Windows는 `%APPDATA%\doi-get\config.toml`, 그 밖에는 `$XDG_CONFIG_HOME/doi-get/config.toml`(없으면 `~/.config/doi-get/config.toml`). 파일이 없으면 기본값으로 돈다. 모르는 키나 틀린 값이 있으면 `ERROR`로 무엇이 틀렸는지 알린다.

```toml
campus_order = ["seoul", "erica"]   # --campus auto의 순서. 하나만 둘 수도 있다
open_access = true                  # Unpaywall로 공개 버전을 먼저 찾을지
unpaywall_email = "you@example.com" # Unpaywall이 요청마다 받는 연락 이메일. 없으면 오픈 액세스 확인을 건너뛴다
request_interval = [3, 5]           # 바깥 요청 사이 간격(초, [최소, 최대])
# download_dir = "~/Papers"         # v1에서 쓴다. 지금은 읽기만 하고 쓰지 않는다
```

| 키 | 기본값 | 꼴 |
|---|---|---|
| `campus_order` | `["seoul", "erica"]` | `"seoul"`, `"erica"` 가운데 겹치지 않게 고른 목록 |
| `open_access` | `true` | `true` 또는 `false` |
| `unpaywall_email` | 없음 | 이메일 주소 문자열 |
| `request_interval` | `[3, 5]` | 숫자 두 개, 0 이상, 최소 ≤ 최대 |
| `download_dir` | 없음 | 폴더 경로 문자열(`~` 쓸 수 있음). v1용 |

## 환경변수

| 이름 | 뜻 |
|---|---|
| `DOIGET_HYU_ID`, `DOIGET_HYU_PASSWORD` | 도서관 아이디·비밀번호. 둘 다 있으면 OS 보안 저장소보다 먼저 쓴다(서버·CI용) |
| `DOIGET_CONFIG_DIR` | 설정 폴더를 바꾼다. `config.toml`과 `session/`을 이 폴더에서 찾는다 |

## 무엇이 어디에 저장되나

| 무엇 | 자리 |
|---|---|
| 아이디·비밀번호 | OS 보안 저장소(Windows 자격 증명 관리자, macOS 키체인, Linux Secret Service). 서비스 이름 `doi-get`. `doi-get vault set`으로 넣고 `vault clear`로 지운다 |
| 도서관 세션(로그인 토큰) | 설정 폴더 아래 `session/library-token.json`. Windows 밖에서는 소유자만 읽게 권한을 둔다. 살아 있으면 다음 실행에서 다시 로그인하지 않고, 만료됐으면 저장한 자격증명으로 한 번 다시 로그인한다 |
| 출판사 쿠키 | 저장하지 않는다. 캠퍼스마다 새 브라우저 컨텍스트를 열고 끝나면 닫는다 |
| PDF | 저장하지 않는다(v0) |

로그와 출력에는 비밀번호, 토큰, 쿠키, OpenAthens 세션 시작 주소의 일회용 값을 가려서(`***`) 남긴다.

## 되는 출판사와 안 되는 출판사

창 없는 브라우저로 실제 확인한 결과다(서울·ERICA 같음).

| 출판사 | 결과 |
|---|---|
| Nature 계열 | 끝까지 된다. 구독하지 않는 저널은 `NOT_SUBSCRIBED` |
| Springer(link.springer.com, 논문과 책의 장) | 끝까지 된다. 구독하지 않으면 `NOT_SUBSCRIBED` |
| Elsevier(ScienceDirect) | 자동화 브라우저를 막아 `BLOCKED` |
| IEEE Xplore | 자동화 브라우저를 막아 `BLOCKED` |
| Wiley, Taylor & Francis | 자동화 브라우저를 막아 `BLOCKED`(Cloudflare 확인 화면) |
| ACS | 논문 페이지는 열리지만 PDF 주소에서 막혀 `BLOCKED` |

위 목록 밖의 출판사는 페이지의 `citation_pdf_url` 태그로 PDF 주소를 찾는다. 태그가 없거나 학외접속이 그 주소를 받지 않으면 `NOT_FOUND`가 난다. `BLOCKED`가 나면 브라우저에서 도서관 사이트로 로그인해 직접 받는다.

## 예절

- 바깥으로 나가는 요청 사이에 3~5초 간격을 둔다(`request_interval`). 간격을 줄이지 않는 것을 권한다.
- 한 번에 DOI 하나만 받는다. 여러 DOI를 한꺼번에 받는 기능은 두지 않았고, 스크립트로 되풀이해 돌리지 않는다. 출판사가 과도한 다운로드를 감지하면 한양대 전체의 접근이 차단될 수 있다.
- 캡차나 사람 확인 화면을 풀거나 우회하지 않는다. 나오면 멈추고 `BLOCKED`로 알린다.

## 이용 안내

개인 이용을 전제로 한다. 받은 PDF를 재배포하지 않는다. 대량 다운로드에 쓰지 않는다. 출판사와 도서관의 이용 조건은 기관의 구독 계약을 따른다.

## 다른 기관

기관마다 다른 값(도서관 API 주소, OpenAthens 지점 값, 학외접속 주소 규칙, 화면 문구)은 패키지 안 `doi_get/institutions/*.toml`(`hanyang-seoul.toml`, `hanyang-erica.toml`)에 있다. 같은 방식(Pyxis 도서관 API와 OpenAthens)을 쓰는 기관은 이 파일을 하나 더 써서 더한다. 지금은 캠퍼스 이름(`seoul`, `erica`)이 코드에도 정해져 있어 새 이름을 쓰려면 `config.py`도 함께 고쳐야 한다.

## 개발

```
uv sync
uv run pytest
uv run ruff check .
```

시험은 저장한 예시 응답(`tests/fixtures/`)으로 돌고 실제 네트워크를 쓰지 않는다. 목표와 결정은 [docs/BRIEF.md](docs/BRIEF.md), 구조는 [docs/ARCH.md](docs/ARCH.md), 할 일은 [docs/PLAN.md](docs/PLAN.md)에 있다.
