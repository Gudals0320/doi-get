# PLAN

지금 하는 일, 다음 할 일, 열린 결정. 끝난 일은 지우고, 정해진 결정은 BRIEF 정한 것 표의 행으로 옮긴다.

## 지금

M0 뼈대. 마일스톤의 항목과 체크는 보드 레인 `doi-get v0`(`atrium plan --all`)에 있고, 여기에는 마일스톤의 뜻과 끝 기준만 둔다.

| 마일스톤 | 무엇 | 끝 기준 |
|---|---|---|
| M0 뼈대 | 패키지, 명령 진입, 판정 모델과 출력(사람용·JSON), 설정, 마스킹, 요청 간격 | `uv run doi-get --help`가 뜨고 시험·검사가 통과한다. JSON 출력 꼴이 ARCH에 적혀 있다 |
| M1 인증 없는 길 | DOI 정리(Crossref), 오픈 액세스 확인(Unpaywall) | 예시 응답으로 `OPEN_ACCESS`·`NOT_FOUND`·`ERROR`가 재현되고, 실제 오픈 액세스 DOI 하나가 `OPEN_ACCESS`로 나온다 |
| M2 인증 | 학외접속 방식 조사, 자격증명(환경변수 → OS 보안 저장소), `vault set|clear`, 한양 SSO 로그인, 세션 저장·재사용, `login --check` | 예시 응답으로 틀린 비밀번호 → `AUTH_FAILED`, 만료된 세션 → 재로그인이 재현되고, 실제 로그인이 한 번 된다 |
| M3 캠퍼스 접근 | 기관 설정 파일, 주소 변환, 페이지 열기, `citation_pdf_url`, 받은 내용으로 판정, 서울 → ERICA 넘어가기. 출판사는 Elsevier | 예시 응답으로 `OK`(서울)·`OK`(ERICA)·`NOT_SUBSCRIBED`·`BLOCKED`가 재현되고, 실제 구독 DOI 하나가 `OK`로 나온다 |
| M4 출판사 넓히기 | IEEE Xplore, Springer Nature, Wiley, ACS, Taylor & Francis의 PDF 주소 규칙 | 출판사마다 예시 응답 시험이 있고 실제 DOI 하나씩 확인했다 |
| M5 배포 | 수용 기준 여섯 가지 시험 묶음, README(설치·재배포 금지), 빌드, PyPI | `uv tool install`로 깨끗한 환경에 설치해 돌아가고 PyPI에 올라가 있다 |

## 다음

- M0가 합쳐지면 M1과 M2의 로그인 없이 되는 부분(자격증명 읽기, `vault`, 세션 저장)을 워커 둘에게 나란히 맡긴다.
- 학외접속 방식 조사는 head가 한다. 실제 로그인이 필요해 자격증명 결정(열린 결정)을 기다린다.
  - 로그인 없이 본 것: `lib.hanyang.ac.kr`(서울)과 `information.hanyang.ac.kr`(ERICA)은 같은 도서관 시스템(Pyxis) 화면이고, 그 API는 로그인 없이는 `needLogin`만 돌려준다. `access.hanyang.ac.kr`은 이 PC에서 DNS 조회가 안 된다. 프록시 주소는 아직 모른다.

## 열린 결정

- 학외접속 방식. 도서관 프록시(주소 앞부분을 붙이는 방식)인지 출판사별 기관 로그인(Shibboleth)인지, 두 캠퍼스가 다른 프록시를 쓰는지. 다음 1번에서 확정한다.
- 이 PC에서 쓸 자격증명. secret-run 금고의 `HYU_SSO_ID`·`HYU_SSO_PASSWORD`는 지금 `course-record`에만 허용돼 있다. doi-get용 허용을 추가할지, OS 보안 저장소에 따로 넣을지.
- Unpaywall에 보낼 연락 이메일. Unpaywall API는 요청마다 이메일을 받는다. 배포하면 사용자마다 달라야 하므로 설정 값으로 받을지, 없으면 오픈 액세스 확인을 건너뛸지.
- PyPI에서 `doi-get` 이름을 쓸 수 있는지 확인하지 않았다.
