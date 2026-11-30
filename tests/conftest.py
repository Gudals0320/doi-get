import pytest

from doi_get.redact import default_redactor


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    # 사용자 설정 폴더를 읽지 않게 한다
    monkeypatch.setenv("DOIGET_CONFIG_DIR", str(tmp_path / "config"))
    default_redactor.clear()
    yield
    default_redactor.clear()
