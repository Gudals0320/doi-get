"""Taylor & Francis(tandfonline.com)."""

from __future__ import annotations

import html
import re
from urllib.parse import unquote, urlsplit

from ..fetch.browser import PageSnapshot
from . import Phrases, Publisher

TANDF = "https://www.tandfonline.com/doi/"

# /doi/10.1080/x, /doi/full/…, /doi/abs/…, /doi/pdf/…, /doi/epdf/…
_DOI_PATH = re.compile(r"/doi/(?:[a-z]+/)?(10\.\d{4,9}/[^?#]+)", re.IGNORECASE)
_META_DOI = re.compile(
    r'<meta\s+name="(?:citation_doi|dc\.Identifier)"[^>]*\scontent="(10\.[^"]+)"', re.IGNORECASE
)


def doi_of(url: str) -> str | None:
    m = _DOI_PATH.search(unquote(urlsplit(url).path))
    return m[1] if m else None


def article_url(url: str) -> str | None:
    """http, www 없는 주소, /doi/abs/ 꼴 → https://www.tandfonline.com/doi/full/<DOI>."""
    doi = doi_of(url)
    return f"{TANDF}full/{doi}" if doi else None


def pdf_url(page: PageSnapshot) -> str | None:
    """citation_pdf_url이 없을 때: /doi/pdf/<DOI>?download=true."""
    doi = doi_of(page.url)
    if doi is None and (m := _META_DOI.search(page.html)):
        doi = html.unescape(m[1]).strip()
    return f"{TANDF}pdf/{doi}?download=true" if doi else None


PUBLISHER = Publisher(
    name="Taylor & Francis",
    hosts=("tandfonline.com",),
    article_url=article_url,
    pdf_url=pdf_url,
    phrases=Phrases(
        # Cloudflare 확인 화면(제목 'Just a moment...'은 COMMON에 있다)
        blocked=(
            "performing security verification",
            "verifies you are not a bot",
        ),
        not_subscribed=(
            "restore content access",
            "purchase this article",
            "log in via your institution",
        ),
    ),
)
