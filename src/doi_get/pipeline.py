"""흐름 뼈대: DOI 해석 → 오픈 액세스 확인 → 캠퍼스 순서대로 시도 → 결과.

각 단계는 Stages에 끼운다. 실제 구현은 resolve(M1), openaccess(M1), 캠퍼스 접근(M2·M3)이 넣는다.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

from .config import CAMPUSES, Config
from .redact import redact
from .verdict import DEFAULT_ALTERNATIVES, Attempt, Code, Result

log = logging.getLogger(__name__)

NOT_IMPLEMENTED = "아직 구현되지 않음"


@dataclass(frozen=True)
class Paper:
    """DOI 해석 결과."""

    doi: str  # 정규화한 DOI
    publisher: str | None = None
    journal: str | None = None
    title: str | None = None
    url: str | None = None  # 출판사 논문 페이지


@dataclass(frozen=True)
class Access:
    """캠퍼스 하나를 시도한 결과."""

    code: Code
    reason: str | None = None
    url: str | None = None  # 연 주소
    pdf_url: str | None = None  # OK일 때 PDF 주소(없으면 url을 쓴다)
    manual_url: str | None = None  # BLOCKED일 때 사용자가 브라우저로 직접 열 학외접속 주소


class StageVerdict(Exception):
    """단계가 판정을 정해 흐름을 끝낼 때 던진다(예: DOI가 없으면 NOT_FOUND)."""

    def __init__(self, code: Code, reason: str) -> None:
        super().__init__(reason)
        self.code = code
        self.reason = reason


class Resolver(Protocol):
    """DOI(또는 doi.org 주소)를 정규화하고 출판사·저널·제목을 채운다."""

    def __call__(self, doi: str) -> Paper: ...


class OpenAccessFinder(Protocol):
    """공개 PDF 주소를 찾으면 돌려주고, 없으면 None."""

    def __call__(self, paper: Paper) -> str | None: ...


class CampusAccessor(Protocol):
    """한 캠퍼스로 인증·주소 변환·페이지 열기·PDF 찾기·판정까지 하고 결과를 낸다."""

    def __call__(self, paper: Paper, campus: str) -> Access: ...


@dataclass(frozen=True)
class Stages:
    resolve: Resolver | None = None
    open_access: OpenAccessFinder | None = None
    access: CampusAccessor | None = None


def campus_order(campus: str, config: Config) -> tuple[str, ...]:
    """auto면 설정의 순서, 아니면 그 캠퍼스만."""
    if campus == "auto":
        return config.campus_order
    if campus not in CAMPUSES:
        raise ValueError(f"모르는 캠퍼스: {campus}")
    return (campus,)


def _describe(exc: BaseException) -> str:
    text = str(exc)
    return redact(f"{type(exc).__name__}: {text}" if text else type(exc).__name__)


def _try_campus(access: CampusAccessor, paper: Paper, campus: str) -> Access:
    try:
        return access(paper, campus)
    except StageVerdict as e:
        return Access(code=e.code, reason=e.reason)
    except Exception as e:
        log.debug("캠퍼스 %s 시도 중 예외", campus, exc_info=True)
        return Access(code=Code.ERROR, reason=_describe(e))


def run(doi: str, stages: Stages, *, config: Config, campus: str = "auto") -> Result:
    """흐름을 돌려 판정 하나를 낸다. 예외를 밖으로 내지 않는다."""
    paper = Paper(doi=doi.strip())
    attempts: list[Attempt] = []

    def finish(code: Code, reason: str | None = None, **kw: object) -> Result:
        return Result(
            code=code,
            doi=paper.doi,
            publisher=paper.publisher,
            journal=paper.journal,
            title=paper.title,
            reason=reason,
            attempts=tuple(attempts),
            **kw,  # type: ignore[arg-type]
        )

    try:
        campuses = campus_order(campus, config)

        if stages.resolve is None:
            return finish(Code.ERROR, f"DOI 해석: {NOT_IMPLEMENTED}")
        paper = stages.resolve(paper.doi)

        if config.open_access:
            if stages.open_access is None:
                return finish(Code.ERROR, f"오픈 액세스 확인: {NOT_IMPLEMENTED}")
            if oa_url := stages.open_access(paper):
                return finish(Code.OPEN_ACCESS, pdf_url=oa_url)

        if stages.access is None:
            return finish(Code.ERROR, f"캠퍼스 접근: {NOT_IMPLEMENTED}")

        for name in campuses:
            out = _try_campus(stages.access, paper, name)
            attempts.append(Attempt(campus=name, code=out.code, reason=out.reason, url=out.url))
            if out.code is Code.NOT_SUBSCRIBED:
                continue  # 이때만 다음 캠퍼스로 넘어간다
            if out.code is Code.OK:
                return finish(Code.OK, out.reason, campus=name, pdf_url=out.pdf_url or out.url)
            return finish(out.code, out.reason, manual_url=out.manual_url)

        return finish(
            Code.NOT_SUBSCRIBED,
            "시도한 모든 캠퍼스에서 구독하지 않음",
            alternatives=DEFAULT_ALTERNATIVES,
        )
    except StageVerdict as e:
        return finish(e.code, e.reason)
    except Exception as e:
        log.debug("흐름 중 예외", exc_info=True)
        return finish(Code.ERROR, _describe(e))
