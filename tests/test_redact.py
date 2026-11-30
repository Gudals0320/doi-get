import logging

from doi_get.redact import (
    MASK,
    RedactFilter,
    Redactor,
    redact,
    redact_headers,
    register_secret,
)


def test_registered_secret():
    r = Redactor()
    r.add("s3cr3t!", None, "")
    assert r.redact("id=me pw=s3cr3t! end") == f"id=me pw={MASK} end"


def test_url_encoded_secret():
    r = Redactor()
    r.add("a b&c")
    assert "a" not in r.redact("pw=a%20b%26c").removeprefix("pw=").replace(MASK, "")
    assert r.redact("pw=a+b%26c") == f"pw={MASK}"


def test_longest_first():
    r = Redactor()
    r.add("abc", "abcdef")
    assert r.redact("abcdef") == MASK


def test_clear():
    r = Redactor()
    r.add("xyz")
    r.clear()
    assert r.redact("xyz") == "xyz"


def test_header_lines():
    text = (
        "GET /\nCookie: JSESSIONID=abc; x=y\nset-cookie: sid=1; Path=/\n"
        "Authorization: Bearer t0k\nAccept: */*"
    )
    out = redact(text)
    for leaked in ("JSESSIONID=abc", "sid=1", "Bearer t0k"):
        assert leaked not in out
    assert f"Cookie: {MASK}" in out and "Accept: */*" in out


def test_header_repr():
    out = redact(str({"Cookie": "a=b", "Accept": "x", "authorization": 'Basic "q"'}))
    assert "a=b" not in out and "Basic" not in out
    assert "'Accept': 'x'" in out
    out = redact('{"Set-Cookie": "sid=9", "ok": 1}')
    assert "sid=9" not in out and '"ok": 1' in out


def test_redact_headers():
    register_secret("tok")
    out = dict(redact_headers({"Cookie": "a=b", "X-Note": "tok here", "Accept": "*/*"}))
    assert out == {"Cookie": MASK, "X-Note": f"{MASK} here", "Accept": "*/*"}


def _logger(stream):
    logger = logging.getLogger("doi_get.test_redact")
    logger.handlers.clear()
    handler = logging.StreamHandler(stream)
    handler.addFilter(RedactFilter())
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    return logger


def test_log_filter_args_and_exception(capsys):
    import io

    buf = io.StringIO()
    log = _logger(buf)
    register_secret("pa55word")
    log.info("로그인 %s / Cookie: %s", "pa55word", "sid=zz")
    try:
        raise RuntimeError("pa55word 거부")
    except RuntimeError:
        log.exception("실패")
    out = buf.getvalue()
    assert "pa55word" not in out and "sid=zz" not in out
    assert "RuntimeError" in out and MASK in out


def test_redact_url():
    from doi_get.redact import redact_url

    url = "https://login.openathens.net/saml/2/sso/x?SAMLRequest=abc%2B&RelayState=r1&keep=1#frag"
    got = redact_url(url)
    assert "abc" not in got and "r1" not in got and "frag" not in got
    assert "SAMLRequest=***" in got and "keep=1" in got
    assert redact_url("https://login.openathens.net/account/sso?t=one") == (
        "https://login.openathens.net/account/sso?t=***"
    )
    assert redact_url("https://www.nature.com/articles/x") == "https://www.nature.com/articles/x"
    assert redact_url(None) == ""
