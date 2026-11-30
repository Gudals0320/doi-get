# PLAN

지금 하는 일, 다음 할 일, 열린 결정. 끝난 일은 지우고, 정해진 결정은 BRIEF 정한 것 표의 행으로 옮긴다.

## 지금

M4 출판사 넓히기를 워커 둘이 나란히 한다. 마일스톤의 항목과 체크는 보드 레인 `doi-get v0`(`atrium plan --all`)에 있고, 여기에는 남은 마일스톤의 뜻과 끝 기준만 둔다.

| 마일스톤 | 무엇 | 끝 기준 |
|---|---|---|
| M4 출판사 넓히기 | IEEE Xplore, Springer Nature, Wiley, ACS, Taylor & Francis의 PDF 주소 규칙 | 출판사마다 예시 응답 시험이 있고 실제 DOI 하나씩 확인했다 |
| M5 배포 | 수용 기준 여섯 가지 시험 묶음, README(설치·재배포 금지), 빌드, PyPI | `uv tool install`로 깨끗한 환경에 설치해 돌아가고 PyPI에 올라가 있다 |

## 다음

- M4가 합쳐지면 M5(수용 기준 시험 묶음, README, 빌드, PyPI)를 맡긴다.
- ERICA에서만 되는 DOI는 아직 못 찾았다(Nature 계열 네 건은 서울에서 되거나 둘 다 안 됐다). M4의 출판사별 실제 확인에서 서울 `NOT_SUBSCRIBED` 뒤 ERICA `OK`가 나오는지 본다. 끝까지 없으면 그 수용 기준은 예시 응답으로만 확인한 것으로 둔다.

## 열린 결정

- Elsevier(ScienceDirect)를 어떻게 할지. 자동화 브라우저가 막혀 지금은 `BLOCKED`다. 후보: `BLOCKED`로 두고 직접 열 주소를 안내, Elsevier 공식 API(키 발급 필요)를 v1에서 검토.
- PyPI에서 `doi-get` 이름을 쓸 수 있는지 확인하지 않았다.
