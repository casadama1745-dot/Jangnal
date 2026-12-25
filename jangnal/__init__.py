"""가는 날이 장날 — AI 여섯이 안 부른 고을의 5일장을 찾는 일력."""

import sys

for _stream in (sys.stdout, sys.stderr):  # 창이 못 쓰는 글자가 나와도 멈추지 않게
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")
