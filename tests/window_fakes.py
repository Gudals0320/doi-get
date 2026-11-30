"""가짜 창 층: WindowApi 호출을 차례로 남긴다."""

from doi_get.fetch.window import ChallengeWindow, Window

AREA = (0, 0, 1920, 1040)  # 작업 영역(작업 표시줄 아래는 뺀다)
ORIGINAL = ("placement", 1)  # 저장해 둔 원래 상태(불투명한 값)


class FakeApi:
    def __init__(self, windows=None, *, cursor=(960, 500), area=AREA, scale=1.0, min_width=0):
        self.wins = (
            windows
            if windows is not None
            else [Window(1, "Just a moment... - Aside", "aside.exe", 1280, 1000)]
        )
        self.calls = []
        self.cursor_at = cursor
        self.area = area
        self.factor = scale
        self.min_width = min_width  # 창이 이보다 좁아지지 않는다
        self.placed = {}
        self.gone = set()
        self.fail = set()  # 이 이름의 호출은 예외를 던진다

    def _rec(self, name, *args):
        self.calls.append((name, *args))
        if name in self.fail:
            raise OSError(name)

    def names(self):
        return [c[0] for c in self.calls]

    def windows(self):
        self._rec("windows")
        return list(self.wins)

    def placement(self, handle):
        self._rec("placement", handle)
        return ORIGINAL

    def set_placement(self, handle, placement):
        self._rec("set_placement", handle, placement)

    def show_normal(self, handle):
        self._rec("show_normal", handle)

    def place_topmost(self, handle, left, top, width, height):
        self._rec("place_topmost", handle, left, top, width, height)
        self.placed[handle] = (left, top, left + max(width, self.min_width), top + height)

    def move(self, handle, left, top):
        self._rec("move", handle, left, top)
        r = self.placed[handle]
        self.placed[handle] = (left, top, left + r[2] - r[0], top + r[3] - r[1])

    def drop_topmost(self, handle):
        self._rec("drop_topmost", handle)

    def foreground(self, handle):
        self._rec("foreground", handle)

    def cursor(self):
        self._rec("cursor")
        return self.cursor_at

    def work_area(self, x, y):
        self._rec("work_area", x, y)
        return self.area

    def rect(self, handle):
        self._rec("rect", handle)
        return self.placed[handle]

    def scale(self, handle):
        return self.factor

    def exists(self, handle):
        self._rec("exists", handle)
        return handle not in self.gone


class ExitHooks:
    """atexit 대신: 건 것과 푼 것을 남긴다."""

    def __init__(self):
        self.hooks = []

    def on(self, fn):
        self.hooks.append(fn)

    def off(self, fn):
        self.hooks = [h for h in self.hooks if h != fn]


def fake_window(api=None, hooks=None):
    api = api if api is not None else FakeApi()
    hooks = hooks if hooks is not None else ExitHooks()
    return ChallengeWindow(api, on_exit=hooks.on, off_exit=hooks.off), api, hooks
