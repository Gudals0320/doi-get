"""보여 주기용: Aside로 example.com을 열고 사람 확인 때와 같은 길로 창을 잠깐 옮겼다 되돌린다.

사람 확인 화면 없이 창 옮기기를 눈으로 본다. 패키지에 싣지 않는다. 로그인하지 않는다.

    uv run python scripts/dev_popup_demo.py [초]

창 제목·주소는 출력하지 않고 자리·크기만 낸다.
"""

from __future__ import annotations

import sys
import time

from doi_get.fetch import aside
from doi_get.fetch.aside import AsideRepl, AsideSession
from doi_get.fetch.ratelimit import RateLimiter
from doi_get.fetch.window import ChallengeWindow

URL = "https://example.com/"


def _size(r: tuple[int, int, int, int]) -> str:
    return f"자리 ({r[0]}, {r[1]}) 크기 {r[2] - r[0]}×{r[3] - r[1]}"


def main(argv: list[str]) -> int:
    hold = float(argv[0]) if argv else 3.0
    exe = aside.find_executable()
    if exe is None:
        print("aside 명령이 없습니다", file=sys.stderr)
        return 1
    win = ChallengeWindow()
    api = win.api
    if api is None:
        print("이 컴퓨터에서는 창을 옮길 수 없습니다(Windows 전용)", file=sys.stderr)
        return 1
    repl = AsideRepl(exe)
    session = AsideSession(
        repl,
        RateLimiter((0, 0)),
        lambda m: print(m.rstrip("\a"), file=sys.stderr),
        hold,
        time.monotonic,
        window=win,
    )
    try:
        repl.call("open", url=URL)
        before: dict[int, tuple] = {}
        for w in api.windows():
            if aside.EXECUTABLE in w.exe:
                before[w.handle] = (api.rect(w.handle), api.placement(w.handle).showCmd)
        print(f"Aside 창 {len(before)}개")
        session.present_challenge("demo")  # 탭 앞으로 → 위젯 스크롤 → 창 옮기기
        handle = win.handle
        if handle is None:
            print("창을 옮기지 못했습니다")
            return 1
        cursor = api.cursor()
        moved = api.rect(handle)
        print(f"전: {_size(before[handle][0])}, 상태 {before[handle][1]}")
        print(f"옮긴 뒤: {_size(moved)}, 커서 {cursor}")
        inside = moved[0] <= cursor[0] <= moved[2] and moved[1] <= cursor[1] <= moved[3]
        print(f"커서가 창 위에 있음: {inside}")
        time.sleep(hold)
    finally:
        session.restore_challenge()
        try:
            repl.call("close")
        finally:
            repl.close()
    time.sleep(0.5)
    after = api.rect(handle)
    show = api.placement(handle).showCmd
    print(f"되돌린 뒤: {_size(after)}, 상태 {show}")
    print(f"원래와 같음: {(after, show) == before[handle]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
