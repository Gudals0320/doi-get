# 브라우저 스냅샷 예시 응답

가짜 브라우저(`tests/browser_fakes.py`)가 돌려주는 페이지 스냅샷과 PDF 확인 결과.

- 페이지: `<이름>.json`(끝 주소 `url`, `status`, `title`, 거친 주소 `chain`, 보이는 글 `text`)과 `<이름>.html`.
- PDF 확인: `<이름>.json`(`url`, `status`, `content_type`, 내용 앞부분 `head`. latin-1 글자로 적는다).

판정에 필요한 부분만 남겨 줄였고 이름·IP·참조 번호·토큰 같은 값은 지웠다.

| 파일 | 출처 |
|---|---|
| `nature_article`, `nature_pdf` | 실제 응답(서울 세션으로 연 10.1038/nature14539)을 줄임 |
| `sciencedirect_blocked` | 실제 응답(headless Chromium으로 연 10.1016/j.cell.2018.02.010, HTTP 403)을 줄임 |
| `nature_paywall`, `nature_paywall_pdf` | Nature 구매 권유 화면을 본떠 손으로 만듦(구독하지 않는 논문은 열어 보지 않았다) |
| `openathens_404`, `openathens_login` | OpenAthens 화면을 본떠 손으로 만듦(실제로는 아직 보지 못했다) |

새 출판사(M4)는 `<출판사>_article`, `<출판사>_pdf`처럼 같은 꼴로 더한다.
