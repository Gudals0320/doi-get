# PLAN

지금 하는 일, 다음 할 일, 열린 결정. 끝난 일은 지우고, 정해진 결정은 BRIEF 정한 것 표의 행으로 옮긴다.

## 지금

차단 대체 경로(M4B)를 준비한다. 사용자가 Aside 탭(ego-browser 창에도 같은 화면이 있다)에서 ScienceDirect의 사람 확인을 한 번 누른 뒤, 그 창에서 논문과 PDF에 닿는지 head가 확인하고 나서 워커에게 맡긴다. 마일스톤의 항목과 체크는 보드 레인 `doi-get v0`(`atrium plan --all`)에 있다.

| 마일스톤 | 무엇 | 끝 기준 |
|---|---|---|
| M4B 차단 대체 경로 | `BLOCKED`가 나오면 실제 브라우저(Aside 또는 ego-browser)로 다시 열어 판정을 마친다. 사람 확인은 사용자가 누른다. 실제 브라우저가 없으면 직접 열 주소를 안내한다 | 차단되던 출판사의 실제 DOI 하나가 사람 확인 한 번 뒤 `OK`로 나오고, 예시 응답 시험이 있다 |
| M5 배포 | 수용 기준 여섯 가지 시험 묶음, README(설치·재배포 금지), 빌드, PyPI | `uv tool install`로 깨끗한 환경에 설치해 돌아가고 PyPI에 올라가 있다 |

## 다음

- M4B에서 함께 볼 것: 차단되던 출판사(Elsevier, IEEE, Wiley, ACS, Taylor & Francis)의 논문 페이지·PDF 주소 규칙과 구독 권유 문구를 실제 화면으로 맞춘다. `citation_pdf_url`이 PDF가 아닌 읽기 화면을 가리키는 출판사(Wiley, IEEE로 짐작)는 출판사 규칙이 그 주소를 고칠 수 있어야 한다. Cloudflare 확인 화면 문구는 출판사 파일 세 곳에 따로 있으니 공통 문구로 모은다.
- ERICA에서만 되는 DOI는 못 찾았다(Nature 계열 네 건, Springer 두 건은 서울에서 되거나 둘 다 안 됐다). "서울 → ERICA로 넘어가기"는 실제로 확인했고 "ERICA에서 `OK`"는 예시 응답으로만 확인했다.
- M4B 뒤에 M5(수용 기준 시험 묶음, README, 빌드, PyPI).

## 열린 결정

- PyPI에서 `doi-get` 이름을 쓸 수 있는지 확인하지 않았다.
