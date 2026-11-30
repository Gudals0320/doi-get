"""Unpaywall로 공개 PDF 주소 찾기. 실패해도 흐름을 멈추지 않고 None을 돌린다."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import quote

import httpx

from .fetch.http import HttpClient
from .pipeline import Paper
from .redact import register_secret

log = logging.getLogger(__name__)

UNPAYWALL_V2 = "https://api.unpaywall.org/v2/"


def _pdf_of(location: Any) -> str | None:
    if isinstance(location, dict):
        url = location.get("url_for_pdf")
        if isinstance(url, str) and url.strip():
            return url.strip()
    return None


def pick_pdf_url(data: Any) -> str | None:
    """best_oa_location.url_for_pdf, 없으면 oa_locations에서 url_for_pdf가 있는 첫 항목."""
    if not isinstance(data, dict):
        return None
    if url := _pdf_of(data.get("best_oa_location")):
        return url
    locations = data.get("oa_locations")
    for loc in locations if isinstance(locations, list) else ():
        if url := _pdf_of(loc):
            return url
    return None


class UnpaywallFinder:
    """OpenAccessFinder: Paper → 공개 PDF 주소 또는 None."""

    def __init__(self, client: HttpClient, email: str | None) -> None:
        self.client = client
        self.email = email
        register_secret(email)  # 이메일은 로그에 남기지 않는다

    def __call__(self, paper: Paper) -> str | None:
        if not self.email:
            log.debug("Unpaywall 이메일 설정(unpaywall_email)이 없어 오픈 액세스 확인을 건너뜀")
            return None
        url = UNPAYWALL_V2 + quote(paper.doi, safe="/")
        try:
            resp = self.client.get(url, params={"email": self.email})
        except httpx.HTTPError as e:
            log.warning("Unpaywall 요청 실패(%s): 오픈 액세스 확인을 건너뜀", type(e).__name__)
            return None
        if resp.status_code == 404:
            log.warning("Unpaywall에 없는 DOI: 오픈 액세스 확인을 건너뜀")
            return None
        if resp.status_code != 200:
            log.warning("Unpaywall 응답 HTTP %s: 오픈 액세스 확인을 건너뜀", resp.status_code)
            return None
        try:
            data = resp.json()
        except ValueError:
            log.warning("Unpaywall 응답을 읽지 못함: 오픈 액세스 확인을 건너뜀")
            return None
        pdf = pick_pdf_url(data)
        log.debug("Unpaywall: %s", f"공개 PDF {pdf}" if pdf else "공개 PDF 없음")
        return pdf
