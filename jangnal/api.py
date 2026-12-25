"""GenRank.com API v2 호출기.

지키는 것 (문서: https://www.genrank.com/api/v2/docs.md)
  - 키는 Authorization 머리글로만 보낸다. 어디에도 적거나 찍지 않는다.
  - 분당 한도는 응답의 X-RateLimit-Limit을 보고 간격을 맞춘다.
  - 429 RATE_LIMITED와 503은 Retry-After만큼 기다렸다 다시 묻는다.
  - 429 QUOTA_EXCEEDED(하루·한 달 한도)는 기다리지 않고 멈춘다.
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

BASE = "https://www.genrank.com/api/v2"
TRIES = 4
LONGEST_WAIT = 120


class ApiError(Exception):
    """다시 물어도 소용없는 응답."""

    def __init__(self, message: str, status: int = 0, code: str = ""):
        super().__init__(message)
        self.status, self.code = status, code


class QuotaExceeded(ApiError):
    """하루나 한 달 한도를 다 씀."""


def send(url: str, headers: dict, timeout: float) -> tuple[int, dict, bytes]:
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


class GenRank:
    def __init__(self, key: str, *, transport=send, sleep=time.sleep, clock=time.monotonic, log=print):
        self._key = key
        self._send, self._sleep, self._clock, self._log = transport, sleep, clock, log
        self._gap = 60 / 10 + 0.1  # 첫 응답을 보기 전에는 기본 키(분당 10건)로 여긴다
        self._last = None
        self.calls = Counter()
        self.waits = 0
        self.per_minute = None
        self.day_left = None
        self.month_left = None
        self.stale = 0

    @property
    def total_calls(self) -> int:
        return sum(self.calls.values())

    def left(self) -> int | None:
        """오늘 더 읽을 수 있는 수. 머리글에 없으면 None."""
        known = [x for x in (self.day_left, self.month_left) if x is not None]
        return min(known) if known else None

    def get(self, path: str, **params) -> dict:
        params = {"language": "ko", **{k: v for k, v in params.items() if v is not None}}
        url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
        name = self._name(path)
        problem = ""
        for attempt in range(1, TRIES + 1):
            self._pace()
            self._last = self._clock()
            self.calls[name] += 1
            try:
                status, headers, body = self._send(
                    url,
                    {"Authorization": f"Bearer {self._key}", "Accept": "application/json", "User-Agent": "jangnal/1.0"},
                    60,
                )
            except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
                problem = f"연결이 안 됨 ({type(e).__name__})"
                self._wait(5 * attempt, problem, path)
                continue
            head = {k.lower(): v for k, v in headers.items()}
            self._read_limits(head)
            data = self._parse(body)
            if status == 200 and isinstance(data, dict):
                if head.get("x-genrank-stale"):
                    self.stale += 1
                return data
            code = data.get("code", "") if isinstance(data, dict) else ""
            text = data.get("error", "") if isinstance(data, dict) else ""
            if status == 429 and code == "QUOTA_EXCEEDED":
                raise QuotaExceeded("오늘 또는 이번 달 한도를 다 썼습니다", status, code)
            if status in (429, 503):
                problem = "잠깐 바쁨" if status == 503 else "분당 한도에 닿음"
                self._wait(self._retry_after(head, data, attempt), problem, path)
                continue
            if status >= 500 or (status == 200 and not isinstance(data, dict)):
                problem = f"응답이 깨짐 ({status})"
                self._wait(4 * attempt, problem, path)
                continue
            if status in (401, 403):
                raise ApiError("키가 맞지 않거나 멈춘 키입니다. GENRANK_API_KEY를 확인하세요", status, code)
            raise ApiError(f"{path}: {status} {code} {text}"[:200], status, code)
        raise ApiError(f"{path}: {TRIES}번 물었지만 답을 못 받았습니다 ({problem})")

    # ── 안쪽 ──

    @staticmethod
    def _name(path: str) -> str:
        """기록에 남길 경로 모양. /categories/abc/questions → /categories/{key}/questions"""
        parts = path.strip("/").split("/")
        if len(parts) > 1 and parts[0] in ("categories", "entities") and parts[1] != "search":
            parts[1] = "{key}" if parts[0] == "categories" else "{id}"
        return "/" + "/".join(parts)

    @staticmethod
    def _parse(body: bytes):
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    @staticmethod
    def _number(value) -> int | None:
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None

    def _read_limits(self, head: dict) -> None:
        limit = self._number(head.get("x-ratelimit-limit"))
        if limit and limit > 0:
            self.per_minute = limit
            self._gap = 60 / limit + 0.1
        day = self._number(head.get("x-quota-remaining"))
        month = self._number(head.get("x-quota-month-remaining"))
        self.day_left = day if day is not None else self.day_left
        self.month_left = month if month is not None else self.month_left

    def _retry_after(self, head: dict, data, attempt: int) -> float:
        seconds = self._number(head.get("retry-after"))
        if seconds is None and isinstance(data, dict):
            seconds = self._number(data.get("retry_after_seconds"))
        return min(LONGEST_WAIT, max(1, seconds if seconds is not None else 10 * attempt) + 1)

    def _pace(self) -> None:
        if self._last is None:
            return
        rest = self._gap - (self._clock() - self._last)
        if rest > 0:
            self._sleep(rest)

    def _wait(self, seconds: float, why: str, path: str) -> None:
        self.waits += 1
        self._log(f"  {why}: {seconds:.0f}초 뒤 다시 묻습니다 ({self._name(path)})")
        self._sleep(seconds)
