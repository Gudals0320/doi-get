# ARCH

코드·데이터·흐름의 지금 구조. 길을 찾는 데 필요한 것만 적고, 조율 값(수치·상한)과 지난 경위는 적지 않는다.

흐름 전체가 돈다. 출판사 규칙은 Elsevier, IEEE, Springer, Wiley, ACS, Taylor & Francis 파일이 있다(Nature는 표준 태그만으로 된다). 창 없는 브라우저로 끝까지 되는 곳은 Nature와 Springer뿐이고, 나머지는 차단 화면에서 `BLOCKED`로 끝난다.

## 흐름

```
DOI
 └─ resolve      표준 DOI 형식으로 정리, Crossref에서 출판사·저널·제목
 └─ openaccess   Unpaywall에 공개 버전이 있으면 여기서 OPEN_ACCESS (설정으로 끌 수 있음)
 └─ 캠퍼스마다 (--campus auto면 서울 → ERICA)
     ├─ auth      도서관 토큰이 살아 있으면 쓰고, 만료됐으면 로그인 API. 그 캠퍼스 지점으로 OpenAthens 세션을 연다
     ├─ institution  논문 주소를 학외접속 주소(redirector)로 변환
     ├─ fetch     세션이 살아 있으면 HTTP, 아니면 브라우저로 페이지 열기
     ├─ locate    citation_pdf_url 태그 → 출판사별 규칙으로 PDF 주소 찾기
     └─ verdict   판정. 서울이 NOT_SUBSCRIBED일 때만 ERICA로 넘어가고, 그 밖의 결과는 바로 낸다
 └─ 출력         사람이 읽는 형식 또는 JSON
```

단계는 `pipeline.Stages`에 끼운다: `resolve`(`Resolver`: DOI → `Paper`), `open_access`(`OpenAccessFinder`: `Paper` → 공개 PDF 주소 또는 None), `access`(`CampusAccessor`: `Paper`, 캠퍼스 → `Access`). 단계가 판정을 정해 끝내려면 `StageVerdict`를 던진다. 조립은 `cli.build_stages`가 한다.

판정은 PDF 주소에서 받은 내용의 앞부분(`Content-Type`과 `%PDF` 머리)을 보고 한다. v0는 받은 내용을 파일로 저장하지 않는다.

## 출력

`--json`은 키 열 개를 늘 같은 순서로 낸다: `code`, `doi`, `campus`, `pdf_url`, `publisher`, `journal`, `title`, `reason`, `attempts`(캠퍼스별 `campus`·`code`·`reason`·`url`), `alternatives`. 없는 값은 `null`이나 빈 목록이다. 종료 코드는 `OK`·`OPEN_ACCESS` 0, 그 밖의 판정 1, 잘못된 사용법 2.

## 학외접속 경로

실제 로그인으로 따라가 확인한 것. 주소 앞부분을 바꾸는 프록시가 아니라 OpenAthens 기관 인증이다. 두 캠퍼스는 같은 계정, 같은 도서관 API를 쓰고 OpenAthens 세션을 어느 지점으로 여느냐만 다르다.

1. 로그인: `POST https://lib.hanyang.ac.kr/pyxis-api/api/login`, JSON `{loginId, password, isFamilyLogin: false, isMobile: false}`. 성공이면 `code`가 `success.loggedIn`이고 `data.accessToken`이 온다. 틀리면 HTTP 200에 `success: false`, `code`가 `warning.authentication.invalidCredential.expansion`이고, 다섯 번 틀리면 10분 동안 잠긴다. 화면 폼이나 포털 SSO 리디렉션은 없다.
2. 토큰 쓰기: 요청 머리 `pyxis-auth-token`. 살아 있는지는 `POST /pyxis-api/api/validate`로 본다(`success.loggedIn` 또는 `error.authentication.needLogin`).
3. OpenAthens 세션 시작: `POST /pyxis-api/<홈페이지 번호>/api/oa-auth`, JSON `{returnUrlType, branchId, returnUrlPath}`. 응답의 `data.data.sessionInitiatorUrl`(`login.openathens.net/account/sso?t=…`)을 브라우저로 열면 그 지점의 OpenAthens 세션이 생긴다.

   | 캠퍼스 | 홈페이지 번호 | `branchId` | `returnUrlType` | OpenAthens에 보이는 소속 |
   |---|---|---|---|---|
   | 서울 | 1 | 3 | `PAIKNAM_PROXY` | 백남 (PAIKNAM) |
   | ERICA | 2 | 9 | `ERICA_PROXY` | 에리카 (ERICA) |

   서울 소속 계정으로 두 지점의 세션이 모두 열린다.
4. 논문 열기: `https://go.openathens.net/redirector/hanyang.ac.kr?url=<논문 주소>`. 출판사의 기관 로그인(SAML, 자동 제출 폼)을 거쳐 논문 페이지로 돌아온다. 기관 식별자는 `https://idp.hanyang.ac.kr/entity`.
5. 출판사별로 확인된 것(창 없는 브라우저, 두 지점 같음):

   | 출판사 | 결과 | 무엇이 나오나 |
   |---|---|---|
   | Nature 계열 | 끝까지 됨 | 페이지에 `citation_pdf_url`, 그 주소가 `application/pdf`와 `%PDF`로 응답. 구독하지 않는 저널은 구매 권유 글 |
   | Springer(link.springer.com) | 끝까지 됨 | Crossref의 `link.springer.com/<DOI>`를 `/article/<DOI>`(책의 장은 `/chapter/<DOI>`)로 바꿔 넘긴다. 구독하지 않으면 "This is a preview of subscription content" |
   | Elsevier(ScienceDirect) | 차단 | 논문 주소에서 403 안내 화면. 창 있는 브라우저와 실제 브라우저에는 Cloudflare 사람 확인(체크박스). 실제 브라우저(Aside)에서 사람이 한 번 누르면 논문 페이지("Brought to you by: Hanyang University")가 열리고, 페이지의 `pdfft` 주소가 `pdf.sciencedirectassets.com`의 `application/pdf`로 간다 |
   | IEEE Xplore | 차단 | `/servlet/wayf.jsp`에서 HTTP 418 "Unusual Traffic Detected" |
   | Wiley, Taylor & Francis | 차단 | `/action/ssostart`에서 Cloudflare 확인 화면(HTTP 403, 제목 "Just a moment...") |
   | ACS | 차단 | 논문 페이지(`citation_pdf_url` 있음)까지는 열리고 PDF 주소에서 Cloudflare 확인 화면 |

   실제 브라우저에서도 브라우저 밖 요청(Aside의 `fetch`)으로 PDF 주소를 받으면 403이 난다. PDF 확인은 탭으로 열어서 한다.

   redirector는 위 출판사의 논문 주소를 받고 `doi.org` 주소는 받지 않는다(출판사 주소로 바꿔서 넘겨야 한다). 차단된 곳의 논문 페이지·PDF 규칙과 구독 권유 문구는 실제 화면으로 확인하지 못한 것이다.

도서관 사이트가 만드는 `gssapps.ebsco-gss.net/openathens/redirector/<번호>?url=` 주소(서울 81401085, ERICA 81401088)는 세션을 연 뒤 위 4번 주소로 넘기는 포장이고, 일부 주소를 404로 만든다. 쓰지 않는다.

## 폴더

```
src/doi_get/
  cli.py            명령 진입: doi-get <DOI>, login --check, vault set|clear, --campus·--json·--verbose
  pipeline.py       위 흐름을 캠퍼스 순서대로 돌린다
  campus.py         한 캠퍼스 시도: 토큰 → OpenAthens 세션 → 논문 열기 → PDF 찾기 → 판정
  config.py         config.toml과 사용자 폴더 경로
  resolve.py        DOI 정규화(`normalize_doi`), Crossref 조회(`CrossrefResolver`)
  openaccess.py     Unpaywall 조회(`UnpaywallFinder`). 이메일 설정이 없거나 요청이 실패하면 건너뛴다
  institution.py    기관 설정 읽기(API 주소, 지점 값, 학외접속 주소 규칙)
  institutions/     기관 설정 파일(패키지에 함께 싣는다): hanyang-seoul.toml, hanyang-erica.toml
  auth/
    credentials.py  환경변수 → OS 보안 저장소 순서로 자격증명 읽기
    library.py      도서관 로그인 API, 토큰 확인(`LibraryClient`)
    openathens.py   캠퍼스 지점의 OpenAthens 세션 시작 주소 받기(`session_initiator_url`)
    session.py      토큰 저장·읽기(`TokenStore`), 살아 있는 토큰 얻기(`get_live_token`: 만료되면 다시 로그인)
  fetch/
    http.py         요청 간격을 지키는 HTTP 부품(`HttpClient`, `make_client`)
    browser.py      출판사 구간을 여는 Playwright 부품(`PlaywrightBrowser`). 캠퍼스마다 새 컨텍스트, 페이지 스냅샷, PDF는 앞부분만 보고 버린다. 브라우저가 없으면 설치 명령을 안내한다
    ratelimit.py    요청 간격
  locate.py         citation_pdf_url 태그 읽기, 없으면 publishers로 넘긴다
  judge.py          받은 내용으로 분류: PDF인지(`is_pdf`), 아니면 차단·OpenAthens 404·로그인 화면·구독 권유(`classify`)
  publishers/       출판사마다 파일 하나에 `PUBLISHER = Publisher(...)`: 호스트, 논문 주소 바꾸기, PDF 주소 규칙, 판정 문구. 파일을 더하면 저절로 등록된다
  verdict.py        판정 코드 일곱 가지, 결과 자료형, 사람용·JSON 출력
  redact.py         로그·출력 마스킹
tests/
  fixtures/         저장해 둔 예시 응답(crossref, unpaywall, library, pages)
  browser_fakes.py, library_fakes.py   가짜 브라우저·가짜 도서관 서버
  test_acceptance.py   BRIEF의 v0 수용 기준 여섯 가지를 cli까지
scripts/dev_run.py   개발용 실행(secret-run이 준 이름을 도구가 읽는 환경변수로 옮긴다). 패키지에 싣지 않는다
docs/               BRIEF, ARCH, PLAN
```

## 경계

- 기관마다 다른 것(API 주소, 지점 값, 학외접속 주소 규칙, OpenAthens 화면 문구)은 `institutions/*.toml`에만 둔다. 코드에 한양대 주소를 적지 않는다.
- 출판사마다 다른 것은 `publishers/`에만 둔다.
- 자격증명은 `auth/credentials.py`만 읽고, 쿠키 파일은 `auth/session.py`만 읽고 쓴다. 둘 다 리포 밖(OS 보안 저장소, 사용자 설정 폴더)에 있다.
- 바깥으로 나가는 요청은 모두 `fetch/`를 거쳐 속도 제한을 받는다.
