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
- 학외접속 조사의 남은 부분은 head가 실제 로그인으로 따라간다: 도서관 로그인이 한양 SSO 화면으로 가는 길, 세션 시작 주소를 받는 API, 그 뒤 출판사까지의 리디렉션, 서울 계정으로 ERICA 지점 번호의 세션이 열리는지.

## 열린 결정

- 캠퍼스 구분이 실제로 어떻게 되는가. 두 기관 번호가 같은 OpenAthens 기관으로 모이므로, 서울에서 안 되고 ERICA에서 되는 경우가 계정 하나로 재현되는지 실제 로그인으로 확인해야 한다. 안 되면 "서울 → ERICA" 순서의 뜻을 다시 정한다.
- PyPI에서 `doi-get` 이름을 쓸 수 있는지 확인하지 않았다.
