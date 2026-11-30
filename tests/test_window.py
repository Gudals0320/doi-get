"""사람 확인 창 옮기기: 가짜 창 층으로 순서·고르기·되돌리기를 본다."""

import pytest
from aside_fakes import FakeRepl, data
from browser_fakes import page
from window_fakes import ORIGINAL, ExitHooks, FakeApi, fake_window

from doi_get.config import parse_config
from doi_get.fetch import aside, real, window
from doi_get.fetch.aside import NOTICE, NOTICE_POPUP, AsideSession
from doi_get.fetch.browser import BrowserError
from doi_get.fetch.ratelimit import RateLimiter
from doi_get.fetch.window import ChallengeWindow, Window, choose, placed

TITLE = "Just a moment..."


def test_present_then_restore_order():
    w, api, hooks = fake_window()
    assert w.present(TITLE)
    assert api.names() == [
        "windows",
        "placement",
        "show_normal",
        "cursor",
        "work_area",
        "place_topmost",
        "rect",
        "foreground",
    ]
    assert hooks.hooks == [w.restore]  # 프로그램이 끝날 때도 되돌리게 걸어 둔다
    _, _, left, top, width, height = api.calls[5]
    assert (width, height) == window.SIZE
    assert left <= 960 <= left + width and top <= 500 <= top + height  # 커서가 창 위에 있다
    api.calls.clear()
    w.restore()
    assert api.names() == ["exists", "drop_topmost", "set_placement"]
    assert api.calls[-1] == ("set_placement", 1, ORIGINAL)
    assert hooks.hooks == []
    api.calls.clear()
    w.restore()  # 두 번 되돌려도 아무것도 하지 않는다
    assert api.calls == []


def test_window_fits_in_cursor_monitor():
    # 둘째 모니터 오른쪽 아래 구석에 커서가 있다
    area = (1920, 0, 3840, 1040)
    w, api, _ = fake_window(FakeApi(cursor=(3830, 1030), area=area))
    assert w.present(TITLE)
    left, top, right, bottom = api.placed[1]
    assert area[0] <= left and right <= area[2] and area[1] <= top and bottom <= area[3]
    assert placed((0, 0), (700, 400), (0, 0, 1920, 1040)) == (0, 0)


def test_min_size_window_is_pushed_back_inside():
    # 창이 최소 너비를 지켜 더 넓어지면 다시 작업 영역 안으로 민다
    w, api, _ = fake_window(FakeApi(cursor=(1915, 300), min_width=900))
    assert w.present(TITLE)
    assert "move" in api.names()
    left, _, right, _ = api.placed[1]
    assert right <= 1920 and right - left == 900


def test_scale_follows_monitor_dpi():
    w, api, _ = fake_window(FakeApi(scale=1.5))
    assert w.present(TITLE)
    assert api.calls[5][4:] == (1080, 690)


def test_no_window_found_does_not_move():
    w, api, hooks = fake_window(FakeApi(windows=[Window(9, "메모장", "notepad.exe", 800, 600)]))
    assert not w.present(TITLE)
    assert api.names() == ["windows"] and hooks.hooks == []
    w.restore()
    assert api.names() == ["windows"]


def test_choose_among_windows():
    a = Window(1, "다른 글 - Aside", "aside.exe", 1200, 900)
    b = Window(2, "Just a moment... - Aside", "aside.exe", 1200, 900)
    small = Window(3, "Just a moment...", "aside.exe", 200, 100)  # 알림 같은 작은 창
    other = Window(4, "Just a moment... - Chrome", "chrome.exe", 1200, 900)
    assert choose([a, b, small, other], TITLE) == 2
    assert choose([a, small, other], TITLE) == 1  # 브라우저 창이 하나면 그것
    assert choose([a, b], "") is None  # 제목을 모르면 고르지 않는다
    assert choose([a, b], "없는 제목") is None
    assert choose([b, Window(5, "Just a moment... - Aside", "aside.exe", 900, 900)], TITLE) is None
    w, api, _ = fake_window(FakeApi(windows=[a, b]))
    assert w.present(TITLE) and api.calls[1] == ("placement", 2)


def test_failure_while_moving_restores():
    api = FakeApi()
    api.fail.add("place_topmost")
    w, _, hooks = fake_window(api)
    assert not w.present(TITLE)
    assert api.names()[-3:] == ["exists", "drop_topmost", "set_placement"]
    assert hooks.hooks == [] and w.handle is None


def test_closed_window_is_not_restored():
    w, api, _ = fake_window()
    w.present(TITLE)
    api.gone.add(1)
    api.calls.clear()
    w.restore()
    assert api.names() == ["exists"]


def test_not_windows_does_nothing(monkeypatch):
    monkeypatch.setattr(window.sys, "platform", "linux")
    assert window.system_api() is None
    w = ChallengeWindow()
    assert not w.present(TITLE)
    w.restore()
    with w.presented(TITLE) as moved:
        assert moved is False


def test_presented_context_restores_on_error():
    w, api, _ = fake_window()
    with pytest.raises(RuntimeError), w.presented(TITLE) as moved:
        assert moved
        raise RuntimeError
    assert api.names()[-1] == "set_placement"


# --- Aside 세션에 이은 것 ---


def session(repl, win, notes, wait_s=6.0):
    clock = iter(range(0, 1000, 2))
    return AsideSession(
        repl, RateLimiter((0, 0)), notes.append, wait_s, lambda: next(clock), window=win
    )


def challenge():
    return data(page("sciencedirect_challenge"))


def test_challenge_passes_window_restored():
    notes = []
    w, api, hooks = fake_window()
    light = {**data(page("sciencedirect_article")), "html": ""}
    repl = FakeRepl(open=[challenge()], poll=[challenge(), light], read=[challenge()], title=TITLE)
    session(repl, w, notes).open("https://a.example/x")
    assert notes == [NOTICE_POPUP.format(seconds=6)]
    assert notes[0].startswith("마우스 옆에 뜬 창에서 사람 확인을 눌러 주세요(6초")
    names = api.names()
    assert names.index("place_topmost") < names.index("set_placement")
    assert names.count("set_placement") == 1 and hooks.hooks == []
    # 앞으로 가져오고 스크롤한 다음 창을 옮긴다. 누르지 않는다
    assert repl.ops() == ["open", "front", "poll", "poll", "read", "close"]


def test_challenge_timeout_window_restored():
    notes = []
    w, api, hooks = fake_window()
    repl = FakeRepl(open=[challenge()], poll=[challenge()] * 10, read=[challenge()], title=TITLE)
    session(repl, w, notes).open("https://a.example/x")
    assert api.names()[-1] == "set_placement" and hooks.hooks == []
    assert repl.ops()[-2:] == ["read", "close"]


def test_challenge_error_window_restored():
    w, api, hooks = fake_window()
    repl = FakeRepl(open=[challenge()], poll=[BrowserError("탭이 사라짐")], title=TITLE)
    with pytest.raises(BrowserError):
        session(repl, w, []).open("https://a.example/x")
    assert api.names()[-1] == "set_placement" and hooks.hooks == []
    assert repl.ops()[-1] == "close"


def test_challenge_interrupted_window_restored():
    w, api, _ = fake_window()
    repl = FakeRepl(open=[challenge()], poll=[KeyboardInterrupt()], title=TITLE)
    with pytest.raises(KeyboardInterrupt):
        session(repl, w, []).open("https://a.example/x")
    assert api.names()[-1] == "set_placement"


def test_window_not_found_keeps_old_notice():
    notes = []
    w, api, _ = fake_window(FakeApi(windows=[]))
    repl = FakeRepl(open=[challenge()], poll=[challenge()] * 10, read=[challenge()], title=TITLE)
    session(repl, w, notes).open("https://a.example/x")
    assert notes == [NOTICE.format(seconds=6)]
    assert "place_topmost" not in api.names()


def test_front_reveals_widget_without_clicking():
    code = aside.op_code("front")
    assert "bringToFront" in code and "scrollIntoView" in code and "page.title()" in code
    for word in ("click", "mouse", "keyboard", "tap(", "check(", "press", "type("):
        assert word not in code


# --- 설정 ---


def test_challenge_popup_setting(monkeypatch):
    assert parse_config({}).challenge_popup is True
    assert parse_config({"challenge_popup": False}).challenge_popup is False
    with pytest.raises(Exception, match="challenge_popup"):
        parse_config({"challenge_popup": "no"})
    monkeypatch.setattr(aside, "find_executable", lambda: "C:/aside.exe")
    limiter = RateLimiter((0, 0))
    on = real.pick("auto", limiter)
    off = real.pick("auto", limiter, popup=False)
    assert isinstance(on.window, ChallengeWindow) and off.window is None


def test_hooks_helper():
    hooks = ExitHooks()
    hooks.on(print)
    hooks.off(print)
    assert hooks.hooks == []
