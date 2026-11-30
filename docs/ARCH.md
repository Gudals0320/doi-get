# ARCH

코드·데이터·흐름의 지금 구조. 길을 찾는 데 필요한 것만 적고, 조율 값(수치·상한)과 지난 경위는 적지 않는다.

코드는 아직 없다. 아래는 개발을 시작할 때 따를 구조이고, 폴더만 만들어 두었다. 파일이 생기면 이 문서를 실제 구조로 고친다.

## 흐름

```
DOI
 └─ resolve      표준 DOI 형식으로 정리, Crossref에서 출판사·저널·제목
 └─ openaccess   Unpaywall에 공개 버전이 있으면 여기서 OPEN_ACCESS (설정으로 끌 수 있음)
 └─ 캠퍼스마다 (--campus auto면 서울 → ERICA)
     ├─ auth      저장한 세션이 살아 있으면 쓰고, 만료됐으면 한양 SSO 로그인
     ├─ institution  논문 주소를 그 캠퍼스의 학외접속 주소로 변환
     ├─ fetch     세션이 살아 있으면 HTTP, 아니면 브라우저로 페이지 열기
     ├─ locate    citation_pdf_url 태그 → 출판사별 규칙으로 PDF 주소 찾기
     └─ verdict   판정. 서울이 NOT_SUBSCRIBED일 때만 ERICA로 넘어가고, 그 밖의 결과는 바로 낸다
 └─ 출력         사람이 읽는 형식 또는 JSON
```

판정은 PDF 주소에서 받은 내용의 앞부분(`Content-Type`과 `%PDF` 머리)을 보고 한다. v0는 받은 내용을 파일로 저장하지 않는다.

## 학외접속 경로

로그인 없이 도서관 사이트 코드와 리디렉션으로 확인한 것. 로그인 뒤 구간은 아직 따라가지 않았다(PLAN).

- 두 캠퍼스 모두 주소 앞부분을 바꾸는 프록시가 아니라 OpenAthens(EBSCO 경유)를 쓴다.
- 주소 규칙: `https://gssapps.ebsco-gss.net/openathens/redirector/<기관 번호>?url=<논문 주소>`. 기관 번호는 서울 `81401085`, ERICA `81401088`.
- 이 주소는 `go.openathens.net/redirector/hanyang.ac.kr`를 거쳐 출판사의 기관 로그인으로 넘어간다(Elsevier는 `auth.elsevier.com/ShibAuth/institutionLogin`, 기관 식별자 `https://idp.hanyang.ac.kr/entity`). 두 기관 번호 모두 여기까지는 같은 곳으로 간다.
- 도서관 사이트는 서울 `lib.hanyang.ac.kr`, ERICA `information.hanyang.ac.kr`이고 API는 둘 다 `https://lib.hanyang.ac.kr/pyxis-api`를 쓴다. 지점 번호는 서울 3, ERICA 9.
- 도서관 사이트는 로그인 토큰과 지점 번호로 OpenAthens 세션 시작 주소(`sessionInitiatorUrl`)를 받아 그리로 보낸다. 캠퍼스 구분은 이 지점 번호에 실리는 것으로 보인다.

## 폴더

```
src/doi_get/
  cli.py            명령 진입: doi-get <DOI>, login --check, vault set|clear, --campus·--json·--verbose
  pipeline.py       위 흐름을 캠퍼스 순서대로 돌린다
  config.py         config.toml과 사용자 폴더 경로
  resolve.py        DOI 정규화, Crossref 조회
  openaccess.py     Unpaywall 조회
  institution.py    기관 설정 읽기, 주소 변환 규칙 적용
  institutions/     기관 설정 파일(패키지에 함께 싣는다): hanyang-seoul.toml, hanyang-erica.toml
  auth/
    credentials.py  환경변수 → OS 보안 저장소 순서로 자격증명 읽기
    sso.py          한양 SSO 로그인 폼 자동화(Playwright), 2단계 인증 감지
    session.py      쿠키 저장·읽기, 만료 판정
  fetch/
    http.py         저장한 쿠키로 하는 가벼운 요청
    browser.py      Playwright로 여는 경로
    ratelimit.py    요청 간격
  locate.py         citation_pdf_url 태그 읽기, 없으면 publishers로 넘긴다
  publishers/       출판사별 PDF 주소 규칙(출판사마다 파일 하나)
  verdict.py        판정 코드 일곱 가지와 근거(받은 내용, 페이지 문구로 분류)
  redact.py         로그·출력 마스킹
tests/
  fixtures/         저장해 둔 예시 응답(수용 기준 재현용)
docs/               BRIEF, ARCH, PLAN
```

## 경계

- 기관마다 다른 것(로그인 방식, 프록시 주소 규칙, 판정 문구)은 `institutions/*.toml`에만 둔다. 코드에 한양대 주소를 적지 않는다.
- 출판사마다 다른 것은 `publishers/`에만 둔다.
- 자격증명은 `auth/credentials.py`만 읽고, 쿠키 파일은 `auth/session.py`만 읽고 쓴다. 둘 다 리포 밖(OS 보안 저장소, 사용자 설정 폴더)에 있다.
- 바깥으로 나가는 요청은 모두 `fetch/`를 거쳐 속도 제한을 받는다.
