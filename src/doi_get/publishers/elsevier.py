"""Elsevier(ScienceDirect, Cell Press)."""

from __future__ import annotations

import html
import re
from urllib.parse import urljoin

from ..fetch.browser import PageSnapshot
from . import Phrases, Publisher

SCIENCEDIRECT = "https://www.sciencedirect.com/science/article/pii/"

_PII = re.compile(r"/(?:retrieve/)?pii/([0-9A-Z()\-]+)", re.IGNORECASE)
# 페이지에 실린 자료(JSON)의 "linkToPdf":"/science/article/pii/.../pdfft?..."
_LINK_TO_PDF = re.compile(r'"linkToPdf"\s*:\s*"([^"]+)"')
# 내려받기 단추의 href
_PDFFT_HREF = re.compile(r'href="([^"]*/pdfft\?[^"]*)"')


def pii_of(url: str) -> str | None:
    m = _PII.search(url)
    return m[1].upper() if m else None


def article_url(url: str) -> str | None:
    """linkinghub.elsevier.com/retrieve/pii/<PII> → sciencedirect.com/science/article/pii/<PII>."""
    pii = pii_of(url)
    return SCIENCEDIRECT + pii if pii else None


def pdf_url(page: PageSnapshot) -> str | None:
    for pattern in (_LINK_TO_PDF, _PDFFT_HREF):
        if m := pattern.search(page.html):
            raw = html.unescape(m[1]).replace("\\u002F", "/").replace("\\/", "/")
            return urljoin(page.url, raw)
    pii = pii_of(page.url)
    return f"{SCIENCEDIRECT}{pii}/pdfft" if pii else None


PUBLISHER = Publisher(
    name="Elsevier",
    hosts=("sciencedirect.com", "linkinghub.elsevier.com", "elsevier.com", "cell.com"),
    article_url=article_url,
    pdf_url=pdf_url,
    phrases=Phrases(
        blocked=(
            "there was a problem providing the content you requested",
            "please confirm you are a human",
        ),
        not_subscribed=(
            "get full text access",
            "purchase pdf",
            "access through your organization",
            "other access options",
        ),
    ),
)
