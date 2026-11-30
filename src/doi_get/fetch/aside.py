"""실제 브라우저(Aside)로 출판사 구간을 여는 부품.

창 없는 브라우저를 막는 출판사를 사용자의 브라우저로 연다. Aside의 `aside repl`(LLM을 쓰지 않는
Playwright 꼴 자바스크립트 실행기)을 캠퍼스마다 하나 띄워 두고 한 줄씩 부른다. 쿠키는 사용자의
브라우저 프로필에 남는다. 이 부품이 연 탭만 닫고, 다른 탭·기록·쿠키는 건드리지 않는다.

사람 확인 화면이 뜨면 사용자에게 알리고 화면이 바뀔 때까지 기다리기만 한다. 누르거나 풀지 않는다.
"""

from __future__ import annotations

import json
import logging
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, Protocol

from ..judge import PDF_TYPE, is_challenge
from ..redact import redact, redact_url
from .browser import DOWNLOAD, BrowserError, BrowserUnavailable, PageSnapshot, PdfProbe
from .ratelimit import RateLimiter
from .window import ChallengeWindow

log = logging.getLogger(__name__)

EXECUTABLE = "aside"
LABEL = "실제 브라우저(Aside)"
WAIT_S = 100.0  # 사람 확인을 기다리는 최대 시간
POLL_MS = 2_000  # 확인 화면이 바뀌었는지 보는 간격
SETTLE_MS = 25_000  # 리디렉션이 멈추기를 기다리는 최대 시간
QUIET_MS = 1_500  # 주소가 이만큼 그대로면 끝난 것으로 본다
CALL_TIMEOUT_S = 130.0  # 한 번 부름에 기다리는 최대 시간(Aside 쪽 제한은 120초)
START_TIMEOUT_S = 30.0
TEXT_LIMIT = 200_000
HTML_LIMIT = 3_000_000
HEAD_BYTES = 1_024  # PDF 확인에 받는 앞부분
MARK = "DOIGET:"
# 끝의 \a는 터미널 벨: 사용자가 다른 창에 있어도 알아채게 한다
NOTICE = "Aside 창에서 사람 확인을 눌러 주세요({seconds}초 기다립니다).\a"
# 창을 마우스 옆으로 옮겼을 때
NOTICE_POPUP = "마우스 옆에 뜬 창에서 사람 확인을 눌러 주세요({seconds}초 기다립니다).\a"

# 사람 확인 위젯(보이게 스크롤만 한다)
WIDGET = ", ".join(
    (
        'iframe[src*="challenges.cloudflare.com"]',
        'iframe[src*="turnstile"]',
        'iframe[src*="hcaptcha"]',
        'iframe[src*="recaptcha"]',
        ".cf-turnstile",
        "#turnstile-wrapper",
        "#challenge-stage",
        ".g-recaptcha",
        ".h-captcha",
        "#px-captcha",
        "#captcha",
    )
)

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def find_executable() -> str | None:
    """aside 명령의 경로. 없으면 None. 시험은 이것을 바꿔 실제 브라우저를 끈다."""
    return shutil.which(EXECUTABLE)


def build(
    limiter: RateLimiter,
    notify: Callable[[str], None] | None = None,
    *,
    popup: bool = True,
) -> AsideBrowser | None:
    """aside 명령이 있으면 부품을 만든다(fetch/real.py의 표에 오른다).

    popup이면 사람 확인 동안 Aside 창을 마우스 옆 작은 창으로 옮긴다(Windows에서만).
    """
    exe = find_executable()
    if exe is None:
        return None
    window = ChallengeWindow() if popup else None
    return AsideBrowser(limiter, executable=exe, notify=notify, window=window)


class Repl(Protocol):
    """aside repl 하나. call(op, ...)은 그 동작의 결과(dict)를 돌려준다."""

    def call(self, op: str, **args: Any) -> dict[str, Any]: ...

    def close(self) -> None: ...


# --- aside repl에 보내는 자바스크립트(한 줄씩 보내므로 // 주석을 쓰지 않는다) ---

_INIT = r"""
globalThis.__dg = {tab: null, chain: []};
globalThis.__dgEsc = (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0");
globalThis.__dgOut = (v) => {
  console.log("DOIGET:" + JSON.stringify(v).replace(/[\u007f-\uffff]/g, __dgEsc));
};
globalThis.__dgRead = async (full, textLimit, htmlLimit) => {
  let last = null;
  for (let i = 0; i < 8; i++) {
    try {
      const r = await page.evaluate((a) => {
        const nav = performance.getEntriesByType("navigation")[0];
        const ct = document.contentType || "";
        const isPdf = ct.toLowerCase().startsWith("application/pdf");
        const body = document.body;
        return {
          url: location.href,
          status: nav && nav.responseStatus ? nav.responseStatus : null,
          title: document.title || "",
          content_type: ct,
          text: isPdf || !body ? "" : body.innerText.slice(0, a[1]),
          html: isPdf || !a[0] ? "" : document.documentElement.outerHTML.slice(0, a[2])
        };
      }, [full, textLimit, htmlLimit]);
      r.chain = __dg.chain.slice();
      return r;
    } catch (e) { last = e; await sleep(500); }
  }
  throw last || new Error("read failed");
};
globalThis.__dgSettle = async (maxMs, quietMs) => {
  const end = Date.now() + maxMs;
  let last = page.url();
  let since = Date.now();
  while (Date.now() < end) {
    await sleep(250);
    const u = page.url();
    if (u !== last) {
      last = u;
      since = Date.now();
      if (__dg.chain[__dg.chain.length - 1] !== u) { __dg.chain.push(u); }
      continue;
    }
    if (Date.now() - since < quietMs) { continue; }
    let rs = null;
    try { rs = await page.evaluate(() => document.readyState); }
    catch (e) { since = Date.now(); continue; }
    if (rs !== "loading") { return; }
  }
};
globalThis.__dgClose = async () => {
  if (__dg.tab) { try { await closeTab(__dg.tab); } catch (e) {} __dg.tab = null; }
};
globalThis.__dgHead = async (n) => page.evaluate(async (n) => {
  try {
    const range = {Range: "bytes=0-" + (n - 1)};
    const res = await fetch(location.href, {headers: range, credentials: "include"});
    const reader = res.body.getReader();
    const parts = [];
    let got = 0;
    while (got < n) {
      const step = await reader.read();
      if (step.done) { break; }
      parts.push(step.value);
      got += step.value.length;
    }
    try { await reader.cancel(); } catch (e) {}
    let s = "";
    for (const p of parts) {
      for (let i = 0; i < p.length && s.length < n; i++) { s += String.fromCharCode(p[i]); }
    }
    return {status: res.status, content_type: res.headers.get("content-type"), head: s};
  } catch (e) { return {fetch_error: String(e)}; }
}, n);
__dgOut({ready: true});
"""

_OPS = {
    "open": (
        "__dg.chain = []; await __dgClose(); __dg.tab = await openTab({url}); "
        "if (!page) {{ __dg.tab = null; __dgOut({{gone: true}}); return; }} "
        "__dg.chain.push(page.url()); await __dgSettle({settle}, {quiet}); "
        "__dgOut(await __dgRead(true, {text}, {html}));"
    ),
    "poll": "await sleep({ms}); __dgOut(await __dgRead(false, 20000, 0));",
    "read": "await __dgSettle({settle}, {quiet}); __dgOut(await __dgRead(true, {text}, {html}));",
    "head": "__dgOut(await __dgHead({bytes}));",
    "close": "await __dgClose(); __dgOut({{closed: true}});",
    "front": (
        "await page.bringToFront(); "
        "const shown = await page.evaluate((sel) => {{ "
        "const el = document.querySelector(sel); "
        "if (el) {{ el.scrollIntoView({{block: 'center', inline: 'center'}}); }} "
        "return !!el; }}, {widget}); "
        "__dgOut({{front: true, shown: shown, title: await page.title()}});"
    ),
}

_DEFAULTS = {
    "settle": SETTLE_MS,
    "quiet": QUIET_MS,
    "text": TEXT_LIMIT,
    "html": HTML_LIMIT,
    "ms": POLL_MS,
    "bytes": HEAD_BYTES,
    "widget": WIDGET,
}


def _one_line_js(code: str) -> str:
    return " ".join(line.strip() for line in code.strip().splitlines() if line.strip())


def op_code(op: str, **args: Any) -> str:
    """동작 하나의 자바스크립트 한 줄. 오류는 {error}로 돌려준다."""
    values = {k: json.dumps(v) for k, v in {**_DEFAULTS, **args}.items()}
    body = _OPS[op].format(**values)
    return (
        "await (async () => { try { " + body + " } catch (e) { "
        "__dgOut({error: String((e && e.message) || e)}); } })();"
    )


INIT_CODE = _one_line_js(_INIT)


def _clean(line: str) -> str:
    return _ANSI.sub("", line).rstrip("\r\n")


class AsideRepl:
    """Repl: `aside repl`을 대화형으로 띄워 한 줄씩 보내고 표시 줄(DOIGET:)의 JSON을 읽는다."""

    def __init__(
        self,
        executable: str,
        *,
        popen: Callable[..., Any] = subprocess.Popen,
        timeout: float = CALL_TIMEOUT_S,
    ) -> None:
        self._timeout = timeout
        try:
            self._proc = popen(
                [executable, "repl"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
        except OSError as e:
            raise BrowserUnavailable(f"{LABEL}를 띄우지 못했습니다: {e}") from None
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()
        self._closed = False
        try:
            self._send(INIT_CODE, START_TIMEOUT_S)
        except BrowserError as e:
            self.close(kill=True)
            raise BrowserUnavailable(str(e)) from None

    def _read(self) -> None:
        try:
            for raw in self._proc.stdout:
                self._lines.put(raw.decode("utf-8", errors="replace"))
        finally:
            self._lines.put(None)

    def call(self, op: str, **args: Any) -> dict[str, Any]:
        return self._send(op_code(op, **args), self._timeout)

    def _send(self, code: str, timeout: float) -> dict[str, Any]:
        if self._closed:
            raise BrowserError(f"{LABEL}가 이미 닫혔습니다")
        try:
            self._proc.stdin.write((code + "\n").encode("utf-8"))
            self._proc.stdin.flush()
        except OSError as e:
            raise BrowserError(f"{LABEL}에 명령을 보내지 못했습니다: {e}") from None
        deadline = time.monotonic() + timeout
        errors: list[str] = []
        while True:
            try:
                raw = self._lines.get(timeout=max(0.0, deadline - time.monotonic()))
            except queue.Empty:
                self.close(kill=True)
                raise BrowserError(f"{LABEL}가 {timeout:.0f}초 안에 답하지 않았습니다") from None
            if raw is None:
                self._closed = True
                raise BrowserError(f"{LABEL}가 끝났습니다{_detail(errors)}")
            line = _clean(raw)
            at = line.find(MARK)
            if at >= 0:
                try:
                    data = json.loads(line[at + len(MARK) :])
                except ValueError:
                    raise BrowserError(f"{LABEL}의 답을 읽지 못했습니다") from None
                if isinstance(data, dict) and "error" in data:
                    raise BrowserError(f"{LABEL}: {redact(str(data['error']))[:300]}")
                if not isinstance(data, dict):
                    raise BrowserError(f"{LABEL}의 답을 읽지 못했습니다")
                return data
            if "Error" in line:
                errors.append(line.strip())
            if line.strip().startswith("[error |"):
                raise BrowserError(f"{LABEL}가 명령을 실행하지 못했습니다{_detail(errors)}")

    def close(self, *, kill: bool = False) -> None:
        if self._closed and not kill:
            return
        self._closed = True
        proc = self._proc
        try:
            if not kill:
                proc.stdin.write(b"exit\n")
                proc.stdin.flush()
            proc.stdin.close()
        except (OSError, ValueError):
            pass
        try:
            proc.wait(timeout=0 if kill else 10)
        except subprocess.TimeoutExpired:
            proc.kill()


def _detail(errors: list[str]) -> str:
    # Aside 출력에는 계정 같은 값이 섞일 수 있어 오류 줄만 가려서 쓴다
    first = next((e for e in errors if "Error" in e), None)
    return f": {redact(first)[:300]}" if first else ""


class AsideBrowser:
    """BrowserFactory: 캠퍼스마다 aside repl을 하나 띄운다."""

    def __init__(
        self,
        limiter: RateLimiter,
        *,
        executable: str = EXECUTABLE,
        start: Callable[[], Repl] | None = None,
        notify: Callable[[str], None] | None = None,
        wait_s: float = WAIT_S,
        clock: Callable[[], float] = time.monotonic,
        window: ChallengeWindow | None = None,
    ) -> None:
        self.limiter = limiter
        self._start = start if start is not None else (lambda: AsideRepl(executable))
        self._notify = notify if notify is not None else _to_stderr
        self.wait_s = wait_s
        self._clock = clock
        self.window = window  # None이면 창을 옮기지 않는다

    @contextmanager
    def session(self) -> Iterator[AsideSession]:
        log.info("%s를 씁니다", LABEL)
        repl = self._start()
        try:
            yield AsideSession(
                repl, self.limiter, self._notify, self.wait_s, self._clock, window=self.window
            )
        finally:
            repl.close()


def _to_stderr(message: str) -> None:
    # --json 출력(표준 출력)을 더럽히지 않게 표준 오류로 낸다
    print(message, file=sys.stderr, flush=True)


def _snapshot(data: dict[str, Any]) -> PageSnapshot:
    return PageSnapshot(
        url=str(data.get("url") or ""),
        status=data.get("status") if isinstance(data.get("status"), int) else None,
        title=str(data.get("title") or ""),
        html=str(data.get("html") or ""),
        text=str(data.get("text") or "")[:TEXT_LIMIT],
        chain=tuple(str(u) for u in data.get("chain") or ()),
    )


def _is_pdf_type(content_type: Any) -> bool:
    return str(content_type or "").split(";")[0].strip().lower() == PDF_TYPE


class AsideSession:
    """Browser: 주소마다 탭 하나를 열어 읽고 닫는다."""

    def __init__(
        self,
        repl: Repl,
        limiter: RateLimiter,
        notify: Callable[[str], None],
        wait_s: float,
        clock: Callable[[], float],
        *,
        window: ChallengeWindow | None = None,
    ) -> None:
        self._repl = repl
        self._limiter = limiter
        self._notify = notify
        self._wait_s = wait_s
        self._clock = clock
        self._window = window

    def _open_through_check(self, url: str) -> dict[str, Any]:
        """탭을 열고, 사람 확인 화면이면 바뀔 때까지 기다린 뒤 읽는다.

        탭이 열리자마자 닫혔으면(주소가 파일 내려받기로 열렸을 때) {"gone": True}를 돌려준다.
        """
        data = self._repl.call("open", url=url)
        if data.get("gone"):
            return data
        phrase = is_challenge(_snapshot(data))
        if phrase is None:
            return data
        log.info("사람 확인 화면('%s'): 사용자를 기다립니다", phrase)
        try:
            self.present_challenge(phrase)
            deadline = self._clock() + self._wait_s
            while self._clock() < deadline:
                light = self._repl.call("poll")
                if is_challenge(_snapshot(light)) is None:
                    log.info("사람 확인 화면이 넘어갔습니다")
                    self.restore_challenge()
                    return self._repl.call("read")
            log.info("%d초 안에 사람 확인 화면이 넘어가지 않았습니다", round(self._wait_s))
        finally:
            # 넘어갔을 때, 시간이 다 됐을 때, 도중에 예외가 났을 때 모두 창을 되돌린다
            self.restore_challenge()
        return self._repl.call("read")

    def present_challenge(self, phrase: str) -> None:
        """ChallengePresenter: 확인 화면 탭을 앞으로 가져와 위젯이 보이게 스크롤하고, Aside 창을
        마우스 옆 작은 창으로 옮겨 맨 앞에 둔 뒤 표준 오류로 알린다(벨 한 번).

        창을 옮기지 못하면(Windows가 아니거나 창을 고르지 못하면) 탭을 앞으로 가져오기만 한다.
        누르거나 키를 보내지 않는다. 되돌리기는 restore_challenge.
        """
        title = ""
        try:
            title = str(self._repl.call("front").get("title") or "")
        except BrowserError as e:
            log.debug("확인 화면 탭을 앞으로 가져오지 못했습니다: %s", e)
        moved = self._window is not None and self._window.present(title)
        notice = NOTICE_POPUP if moved else NOTICE
        self._notify(notice.format(seconds=round(self._wait_s)))

    def restore_challenge(self) -> None:
        """옮긴 창을 원래 자리·크기·상태로 되돌린다(두 번 불러도 된다)."""
        if self._window is not None:
            self._window.restore()

    def _close_tab(self) -> None:
        try:
            self._repl.call("close")
        except BrowserError as e:
            log.debug("탭을 닫지 못했습니다: %s", e)

    def open(self, url: str) -> PageSnapshot:
        log.debug("%s 열기 %s", LABEL, redact_url(url))
        with self._limiter.slot(url):
            try:
                data = self._open_through_check(url)
            except BrowserError as e:
                raise BrowserError(_hide(str(e), url)) from None
            finally:
                self._close_tab()
        if data.get("gone"):
            raise BrowserError(
                f"{LABEL}의 탭이 열리자마자 닫혔습니다(파일 내려받기로 열렸을 수 있습니다): "
                f"{redact_url(url)}"
            )
        snap = _snapshot(data)
        log.debug(
            "%s 끝 %s (HTTP %s, 제목 %r)",
            LABEL,
            redact_url(snap.url),
            snap.status,
            redact(snap.title),
        )
        return snap

    def probe_pdf(self, url: str) -> PdfProbe:
        """PDF 주소를 탭으로 연다. PDF 문서로 뜨면 그 탭 안에서 앞부분을 받아 본다.

        브라우저 밖 요청(Aside의 fetch)은 출판사가 막으므로 쓰지 않는다.
        """
        log.debug("%s PDF 확인 %s", LABEL, redact_url(url))
        with self._limiter.slot(url):
            try:
                data = self._open_through_check(url)
                head: dict[str, Any] | None = None
                if _is_pdf_type(data.get("content_type")):
                    head = self._repl.call("head")
            except BrowserError as e:
                raise BrowserError(_hide(str(e), url)) from None
            finally:
                self._close_tab()
        probe = _probe(data, head, url)
        log.debug(
            "%s PDF 확인 끝 %s (HTTP %s, %s, 머리 %r%s)",
            LABEL,
            redact_url(probe.url),
            probe.status,
            probe.content_type,
            probe.head[:5],
            "" if probe.head_read else ", 앞부분을 읽지 못함",
        )
        return probe


def _probe(data: dict[str, Any], head: dict[str, Any] | None, asked: str = "") -> PdfProbe:
    if data.get("gone"):
        # 파일 내려받기로 열려 탭이 닫혔다: 내용을 볼 수 없다(브라우저의 내려받기 폴더에 남는다)
        log.warning("PDF 주소가 파일 내려받기로 열렸습니다. 브라우저의 내려받기 폴더를 확인하세요")
        return PdfProbe(url=asked, content_type=DOWNLOAD, head=b"", head_read=False)
    url = str(data.get("url") or "")
    status = data.get("status") if isinstance(data.get("status"), int) else None
    ctype = str(data.get("content_type") or "") or None
    if head is None:
        # PDF 문서가 아니다: 받은 화면의 HTML을 문구로 보게 넘긴다
        raw = str(data.get("html") or "")
        if not raw:
            raw = f"<title>{data.get('title') or ''}</title>{data.get('text') or ''}"
        return PdfProbe(
            url=url,
            status=status,
            content_type=ctype or "text/html",
            head=raw.encode("utf-8")[: 64 * 1024],
        )
    text = head.get("head")
    if isinstance(text, str) and text:
        return PdfProbe(
            url=url,
            status=status if status is not None else head.get("status"),
            content_type=str(head.get("content_type") or ctype or ""),
            head=text.encode("latin-1", errors="replace"),
        )
    log.debug("탭 안에서 PDF 앞부분을 받지 못했습니다: %s", redact(str(head.get("fetch_error"))))
    return PdfProbe(url=url, status=status, content_type=ctype, head=b"", head_read=False)


def _hide(message: str, url: str) -> str:
    """오류 글에 연 주소(일회용 값)가 들어 있으면 가린다."""
    return redact(message.replace(url, redact_url(url)))
