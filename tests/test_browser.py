"""브라우저 부품: 실제 브라우저를 띄우지 않고 설치 안내만 본다."""

import pytest

from doi_get.fetch import browser as br
from doi_get.fetch.ratelimit import RateLimiter
from doi_get.pipeline import StageVerdict
from doi_get.verdict import Code


class _Error(Exception):
    pass


def fake_playwright(monkeypatch, message):
    import playwright.sync_api as api

    class Chromium:
        def launch(self, **kw):
            raise api.Error(message)

    class PW:
        chromium = Chromium()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(api, "sync_playwright", lambda: PW())


def test_missing_browser_hint(monkeypatch):
    fake_playwright(
        monkeypatch,
        "BrowserType.launch: Executable doesn't exist at C:\\x\\chrome.exe\n"
        "Looks like Playwright was just installed. Please run: playwright install",
    )
    with pytest.raises(StageVerdict) as e:
        with br.PlaywrightBrowser(RateLimiter((0, 0))).session():
            pass
    assert e.value.code is Code.ERROR
    assert "playwright install chromium" in e.value.reason


def test_other_launch_error(monkeypatch):
    fake_playwright(monkeypatch, "launch failed: something\ncall log: ...")
    with pytest.raises(br.BrowserError, match="something"):
        with br.PlaywrightBrowser(RateLimiter((0, 0))).session():
            pass


def test_one_line_redacts(monkeypatch):
    from doi_get.redact import register_secret

    register_secret("https://login.openathens.net/account/sso?t=abc")
    text = br._one_line(_Error("goto: https://login.openathens.net/account/sso?t=abc\nmore"))
    assert "t=abc" not in text and "more" not in text
