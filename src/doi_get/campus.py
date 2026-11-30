"""한 캠퍼스 시도: 토큰 → OpenAthens 세션 → 논문 열기 → PDF 찾기 → 판정.

브라우저 부품(BrowserFactory)과 도서관 API 부품을 주입받는다.
캠퍼스마다 브라우저 컨텍스트를 새로 연다.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from urllib.parse import urlsplit

from . import publishers
from .auth.credentials import Credentials, find_credentials
from .auth.library import LibraryClient, LibraryError
from .auth.openathens import session_initiator_url
from .auth.session import TokenStore, get_live_token
from .fetch.browser import Browser, BrowserError, BrowserFactory, PageSnapshot
from .institution import Institution, load_institution
from .judge import Screen, classify, is_pdf, probe_as_page
from .locate import find_pdf_url
from .pipeline import Access, Paper
from .redact import redact, redact_url
from .verdict import Code

log = logging.getLogger(__name__)

REFUSED = frozenset({401, 403})


class _Retry(Exception):
    """학외접속 로그인으로 떨어졌다: 세션을 다시 연다."""

    def __init__(self, phrase: str | None, url: str) -> None:
        super().__init__(phrase)
        self.phrase = phrase
        self.url = url


class CampusAccess:
    """CampusAccessor 구현."""

    def __init__(
        self,
        browser: BrowserFactory,
        library: Callable[[Institution], LibraryClient],
        *,
        store: TokenStore | None = None,
        credentials: Callable[[], Credentials | None] = find_credentials,
        institution: Callable[[str], Institution] = load_institution,
    ) -> None:
        self._browser = browser
        self._library = library
        self._store = store
        self._credentials = credentials
        self._institution = institution

    def __call__(self, paper: Paper, campus: str) -> Access:
        inst = self._institution(campus)
        if not paper.url:
            return Access(
                Code.NOT_FOUND, "Crossref에 출판사 논문 주소가 없어 학외접속으로 열 수 없음"
            )
        target = publishers.article_url(paper.url)
        library = self._library(inst)
        try:
            token = get_live_token(library, self._store, self._credentials).token
            with self._browser.session() as browser:
                for round_ in (1, 2):
                    try:
                        return self._once(browser, inst, library, token, target)
                    except _Retry as e:
                        if round_ == 2:
                            return Access(
                                Code.AUTH_FAILED,
                                "OpenAthens 세션을 다시 열었지만 또 학외접속 로그인 화면"
                                f"('{e.phrase}')으로 떨어졌습니다",
                                url=redact_url(e.url),
                            )
                        log.info("학외접속 로그인 화면으로 떨어져 세션을 한 번 더 엽니다")
        except (LibraryError, BrowserError) as e:
            return Access(Code.ERROR, redact(str(e)))
        raise AssertionError("닿지 않는 곳")

    def _once(
        self,
        browser: Browser,
        inst: Institution,
        library: LibraryClient,
        token: str,
        target: str,
    ) -> Access:
        # 세션 시작 주소를 연다. 끝 화면이 OpenAthens 404여도 세션은 생긴 것이라 무시한다
        start = browser.open(session_initiator_url(library, token, target))
        seen = classify(start, inst.pages, publishers.phrases_for(start.url))
        if seen.screen is Screen.BLOCKED:
            return _blocked(seen.phrase, start)

        # 세션 시작이 곧바로 논문 출판사에 닿았으면 그 페이지를 쓰고, 아니면 redirector를 연다
        if seen.screen in (Screen.OTHER, Screen.NOT_SUBSCRIBED) and _same_site(start.url, target):
            page = start
        else:
            page = browser.open(inst.redirect_url(target))
        where = redact_url(page.url)
        phrases = publishers.phrases_for(target, page.url)
        seen = classify(page, inst.pages, phrases)
        if seen.screen is Screen.BLOCKED:
            return _blocked(seen.phrase, page)
        if seen.screen is Screen.LOGIN:
            raise _Retry(seen.phrase, page.url)
        if seen.screen is Screen.PROXY_NOT_FOUND:
            return Access(
                Code.NOT_FOUND,
                f"학외접속이 이 출판사 주소를 받지 않습니다('{seen.phrase}' 화면). "
                "지원하지 않는 출판사일 수 있습니다",
                url=where,
            )

        pdf = find_pdf_url(page)
        if pdf is None:
            if seen.screen is Screen.NOT_SUBSCRIBED:
                return _not_subscribed(seen.phrase, where)
            return Access(Code.NOT_FOUND, "논문 페이지에서 PDF 주소를 찾지 못했습니다", url=where)

        probe = browser.probe_pdf(pdf)
        if is_pdf(probe):
            return Access(Code.OK, url=where, pdf_url=redact_url(pdf))

        # PDF가 아니면 받은 화면의 문구로 나눈다
        got = probe_as_page(probe)
        seen_pdf = classify(got, inst.pages, publishers.phrases_for(target, page.url, probe.url))
        if seen_pdf.screen is Screen.BLOCKED:
            return _blocked(seen_pdf.phrase, got)
        if seen_pdf.screen is Screen.LOGIN:
            raise _Retry(seen_pdf.phrase, probe.url)
        for s in (seen_pdf, seen):
            if s.screen is Screen.NOT_SUBSCRIBED:
                return _not_subscribed(s.phrase, where)
        what = f"HTTP {probe.status}, {probe.content_type or 'Content-Type 없음'}"
        if probe.status in REFUSED:
            return Access(Code.NOT_SUBSCRIBED, f"PDF 주소가 접근을 거절했습니다({what})", url=where)
        return Access(Code.NOT_FOUND, f"PDF 주소가 PDF를 주지 않았습니다({what})", url=where)


def _same_site(url: str, target: str) -> bool:
    """url이 target과 같은 호스트이거나 같은 출판사 규칙의 호스트인지."""
    host = (urlsplit(url).hostname or "").lower()
    if host and host == (urlsplit(target).hostname or "").lower():
        return True
    pub = publishers.for_url(target)
    return pub is not None and pub.matches(url)


def _blocked(phrase: str | None, page: PageSnapshot) -> Access:
    return Access(
        Code.BLOCKED,
        f"봇 차단·캡차 화면('{phrase}')이 나와 멈췄습니다. 우회하지 않습니다",
        url=redact_url(page.url),
    )


def _not_subscribed(phrase: str | None, where: str) -> Access:
    return Access(Code.NOT_SUBSCRIBED, f"구매·구독 권유 화면('{phrase}')", url=where)
