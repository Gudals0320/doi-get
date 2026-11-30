"""개발용 실행. 패키지에 싣지 않는다.

secret-run이 준 HYU_SSO_ID·HYU_SSO_PASSWORD를 도구가 읽는 DOIGET_HYU_ID·DOIGET_HYU_PASSWORD로
옮긴 뒤 doi_get.cli.main(인자)을 부른다.

    secret-run doi-get -- uv run python scripts/dev_run.py login --check
"""

from __future__ import annotations

import os
import sys

MOVES = (("HYU_SSO_ID", "DOIGET_HYU_ID"), ("HYU_SSO_PASSWORD", "DOIGET_HYU_PASSWORD"))


def main(argv: list[str]) -> int:
    for src, dst in MOVES:
        value = os.environ.pop(src, None)
        if value:
            os.environ[dst] = value
    from doi_get.cli import main as cli_main

    return cli_main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
