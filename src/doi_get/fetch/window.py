"""사람 확인 화면이 뜬 실제 브라우저 창을 마우스 옆 작은 창으로 옮겼다가 되돌리는 부품.

Windows에서만 움직인다(user32를 ctypes로 부른다). 다른 OS에서는 아무것도 하지 않는다.
창을 옮기고 맨 앞에 보이게만 한다. 클릭·키 입력은 보내지 않는다.
창 제목은 고르는 데만 쓰고 로그에 남기지 않는다.
"""

from __future__ import annotations

import atexit
import logging
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Protocol

log = logging.getLogger(__name__)

# 작은 창 크기(96 DPI 기준 논리 크기). Aside는 너비 700쯤보다 작게 줄지 않는다
SIZE = (720, 460)
MIN_SIZE = (300, 200)  # 이보다 작은 창(알림·메뉴)은 브라우저 창으로 보지 않는다
ABOVE_CURSOR = 40  # 커서가 창 제목 줄 근처에 오게 창 위쪽을 이만큼 위에 둔다

Rect = tuple[int, int, int, int]  # left, top, right, bottom


@dataclass(frozen=True)
class Window:
    handle: int
    title: str
    exe: str  # 실행 파일 이름(경로 없이, 소문자)
    width: int
    height: int


class WindowApi(Protocol):
    """user32를 감싼 얇은 층. 시험은 가짜를 넣어 부른 순서를 본다."""

    def windows(self) -> list[Window]: ...  # 보이고 제목이 있는 최상위 창

    def placement(self, handle: int) -> Any: ...  # 지금 자리·크기·상태(그대로 되돌릴 값)

    def set_placement(self, handle: int, placement: Any) -> None: ...

    def show_normal(self, handle: int) -> None: ...  # 최소화·최대화를 푼다

    def place_topmost(self, handle: int, left: int, top: int, width: int, height: int) -> None: ...

    def move(self, handle: int, left: int, top: int) -> None: ...

    def drop_topmost(self, handle: int) -> None: ...

    def foreground(self, handle: int) -> None: ...

    def cursor(self) -> tuple[int, int]: ...

    def work_area(self, x: int, y: int) -> Rect: ...  # 그 점이 있는 모니터의 작업 영역

    def rect(self, handle: int) -> Rect: ...

    def scale(self, handle: int) -> float: ...  # 창이 있는 모니터의 배율(1.0 = 96 DPI)

    def exists(self, handle: int) -> bool: ...


def system_api() -> WindowApi | None:
    """이 컴퓨터의 창 층. Windows가 아니거나 user32를 못 쓰면 None."""
    if sys.platform != "win32":
        return None
    try:
        from ._win32 import Win32Api

        return Win32Api()
    except (ImportError, OSError, AttributeError) as e:
        log.debug("창 다루기를 쓸 수 없습니다: %s", e)
        return None


def is_aside(exe: str) -> bool:
    return "aside" in exe


def choose(
    windows: list[Window], title: str, match: Callable[[str], bool] = is_aside
) -> int | None:
    """옮길 창. 브라우저 창이 하나면 그것, 여럿이면 제목에 탭 제목이 든 것 하나. 못 고르면 None."""
    found = [
        w for w in windows if match(w.exe) and w.width >= MIN_SIZE[0] and w.height >= MIN_SIZE[1]
    ]
    if len(found) == 1:
        return found[0].handle
    title = title.strip()
    if not title:
        return None
    named = [w for w in found if title in w.title]
    return named[0].handle if len(named) == 1 else None


def placed(cursor: tuple[int, int], size: tuple[int, int], area: Rect) -> tuple[int, int]:
    """커서 옆(가로 가운데, 커서가 위쪽에 오게) 자리. 작업 영역 안에 다 들어오게 민다."""
    x, y = cursor
    w, h = size
    left_, top_, right_, bottom_ = area
    left = max(left_, min(x - w // 2, right_ - w))
    top = max(top_, min(y - ABOVE_CURSOR, bottom_ - h))
    return left, top


class ChallengeWindow:
    """사람 확인 동안 브라우저 창을 커서 옆 작은 창으로 옮기고, 끝나면 되돌린다.

    present()가 True를 돌려주면 restore()를 꼭 부른다(두 번 불러도 된다). 프로그램이 끝날 때도
    되돌리게 atexit에 걸어 둔다.
    """

    def __init__(
        self,
        api: WindowApi | None = None,
        *,
        size: tuple[int, int] = SIZE,
        match: Callable[[str], bool] = is_aside,
        on_exit: Callable[[Callable[[], None]], Any] = atexit.register,
        off_exit: Callable[[Callable[[], None]], Any] = atexit.unregister,
    ) -> None:
        self._api = api if api is not None else system_api()
        self._size = size
        self._match = match
        self._on_exit = on_exit
        self._off_exit = off_exit
        self._saved: tuple[int, Any] | None = None

    @property
    def handle(self) -> int | None:
        """옮겨 둔 창(없으면 None)."""
        return self._saved[0] if self._saved else None

    @property
    def api(self) -> WindowApi | None:
        return self._api

    def present(self, title: str) -> bool:
        """탭 제목이 title인 브라우저 창을 커서 옆 작은 창으로 옮겨 맨 앞에 둔다. 옮겼으면 True."""
        api = self._api
        if api is None:
            return False
        self.restore()  # 앞서 옮긴 창이 남아 있으면 먼저 되돌린다
        try:
            handle = choose(api.windows(), title, self._match)
            if handle is None:
                log.debug("옮길 브라우저 창을 고르지 못했습니다")
                return False
            self._saved = (handle, api.placement(handle))
        except Exception as e:  # noqa: BLE001 - 창을 못 다뤄도 기다리기는 잇는다
            log.debug("브라우저 창을 찾지 못했습니다: %s", e)
            return False
        self._on_exit(self.restore)
        try:
            self._move(api, handle)
        except Exception as e:  # noqa: BLE001
            log.debug("브라우저 창을 옮기지 못했습니다: %s", e)
            self.restore()
            return False
        log.debug("브라우저 창을 마우스 옆으로 옮겼습니다")
        return True

    def _move(self, api: WindowApi, handle: int) -> None:
        api.show_normal(handle)
        cursor = api.cursor()
        area = api.work_area(*cursor)
        scale = api.scale(handle) or 1.0
        width = min(round(self._size[0] * scale), area[2] - area[0])
        height = min(round(self._size[1] * scale), area[3] - area[1])
        left, top = placed(cursor, (width, height), area)
        api.place_topmost(handle, left, top, width, height)
        # 창이 최소 크기를 지켜 더 커졌으면 다시 작업 영역 안으로 민다
        r = api.rect(handle)
        got = (r[2] - r[0], r[3] - r[1])
        if got != (width, height):
            again = placed(cursor, got, area)
            if again != (r[0], r[1]):
                api.move(handle, *again)
        api.foreground(handle)

    def restore(self) -> None:
        """옮긴 창을 원래 자리·크기·상태로 되돌린다. 옮긴 게 없으면 아무것도 하지 않는다."""
        saved, self._saved = self._saved, None
        if saved is None or self._api is None:
            return
        try:
            self._off_exit(self.restore)
        except Exception:  # noqa: BLE001
            pass
        handle, placement = saved
        try:
            if not self._api.exists(handle):
                return
            self._api.drop_topmost(handle)
            self._api.set_placement(handle, placement)
            log.debug("브라우저 창을 원래대로 되돌렸습니다")
        except Exception as e:  # noqa: BLE001
            log.debug("브라우저 창을 되돌리지 못했습니다: %s", e)

    @contextmanager
    def presented(self, title: str) -> Iterator[bool]:
        """with 안에서만 창을 옮겨 둔다."""
        try:
            yield self.present(title)
        finally:
            self.restore()
