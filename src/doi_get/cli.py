"""명령 진입: doi-get <DOI>, login --check, vault set|clear."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from typing import NoReturn

import httpx

from . import __version__
from .config import CAMPUS_LABELS, CAMPUSES, Config, ConfigError, load_config
from .fetch.http import make_client
from .openaccess import UnpaywallFinder
from .pipeline import Stages, run
from .redact import RedactFilter
from .resolve import CrossrefResolver
from .verdict import Code, Result, exit_code, render_text, to_json

USAGE_ERROR = 2

USAGE = """doi-get <DOI|doi.org URL> [--campus seoul|erica|auto] [--json] [--verbose]
       doi-get login --check
       doi-get vault set|clear"""

EPILOG = """다른 명령:
  doi-get login --check     자격증명·세션 상태 확인
  doi-get vault set|clear   자격증명 저장/삭제

종료 코드: 0 OK·OPEN_ACCESS, 1 그 밖의 판정, 2 잘못된 사용법"""


class _Formatter(argparse.RawDescriptionHelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):  # type: ignore[no-untyped-def]
        super().add_usage(usage, actions, groups, prefix="사용법: ")


class _Parser(argparse.ArgumentParser):
    def __init__(self, **kw) -> None:  # type: ignore[no-untyped-def]
        super().__init__(formatter_class=_Formatter, add_help=False, **kw)
        self._positionals.title = "인자"
        self._optionals.title = "선택"
        self.add_argument("-h", "--help", action="help", help="이 도움말을 보이고 끝낸다")

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(USAGE_ERROR, f"{self.prog}: 오류: {message}\n")


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(
        prog="doi-get",
        usage=USAGE,
        description="DOI 하나로 한양대 기관 인증을 거쳐 논문 PDF에 닿는다.",
        epilog=EPILOG,
    )
    p.add_argument("doi", metavar="DOI", help="DOI 또는 doi.org 주소")
    p.add_argument(
        "--campus",
        choices=("auto", *CAMPUSES),
        default="auto",
        help="시도할 캠퍼스(기본 auto: 서울 먼저, 안 되면 ERICA)",
    )
    p.add_argument("--json", action="store_true", help="판정 결과를 JSON으로 낸다")
    p.add_argument("-v", "--verbose", action="store_true", help="자세한 로그를 낸다")
    p.add_argument(
        "--version", action="version", version=f"doi-get {__version__}", help="판 번호를 보인다"
    )
    return p


def build_login_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="doi-get login", description="자격증명·세션 상태를 확인한다.")
    p.add_argument("--check", action="store_true", help="로그인 상태만 확인한다")
    return p


def build_vault_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="doi-get vault", description="자격증명을 OS 보안 저장소에 넣거나 지운다.")
    p.add_argument("action", choices=("set", "clear"), help="set: 저장, clear: 삭제")
    return p


def build_stages(config: Config, *, transport: httpx.BaseTransport | None = None) -> Stages:
    """실제 단계를 조립한다. M2·M3가 access를 여기에 끼운다. 시험은 transport를 넣는다."""
    client = make_client(config, transport=transport)
    return Stages(
        resolve=CrossrefResolver(client),
        open_access=UnpaywallFinder(client, config.unpaywall_email),
    )


def setup_logging(verbose: bool) -> None:
    logger = logging.getLogger("doi_get")
    for h in list(logger.handlers):
        if getattr(h, "_doi_get", False):
            logger.removeHandler(h)
    handler = logging.StreamHandler(sys.stderr)
    handler._doi_get = True  # type: ignore[attr-defined]
    handler.addFilter(RedactFilter())
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG if verbose else logging.WARNING)


def _utf8_stdout() -> None:
    enc = (getattr(sys.stdout, "encoding", None) or "").lower().replace("-", "")
    if enc != "utf8" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def _not_implemented(what: str) -> int:
    print(f"{what}: 아직 구현되지 않았습니다.", file=sys.stderr)
    return 1


def _cmd_login(argv: Sequence[str]) -> int:
    build_login_parser().parse_args(argv)
    return _not_implemented("doi-get login")


def _cmd_vault(argv: Sequence[str]) -> int:
    ns = build_vault_parser().parse_args(argv)
    return _not_implemented(f"doi-get vault {ns.action}")


def _cmd_fetch(argv: Sequence[str]) -> int:
    ns = build_parser().parse_args(argv)
    setup_logging(ns.verbose)
    try:
        config = load_config()
    except ConfigError as e:
        result = Result(code=Code.ERROR, doi=ns.doi.strip(), reason=f"설정 파일 오류: {e}")
    else:
        result = run(ns.doi, build_stages(config), config=config, campus=ns.campus)

    if ns.json:
        _utf8_stdout()
        print(to_json(result))
    else:
        print(render_text(result, verbose=ns.verbose, labels=CAMPUS_LABELS))
    return exit_code(result)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["login"]:
        return _cmd_login(args[1:])
    if args[:1] == ["vault"]:
        return _cmd_vault(args[1:])
    return _cmd_fetch(args)
