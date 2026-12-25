"""장날, 음력, 빨간 날."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
WEEKDAYS = "월화수목금토일"

# 장날 묶음. 끝자리 두 개가 닷새마다 돌아온다.
CYCLES = {"1-6": (1, 6), "2-7": (2, 7), "3-8": (3, 8), "4-9": (4, 9), "5-10": (5, 0)}
SPOKEN = {"1-6": "일육일", "2-7": "이칠일", "3-8": "삼팔일", "4-9": "사구일", "5-10": "오십일"}

# 관공서 공휴일 (2027년 월력요항). 해마다 한 번 다음 해 것을 더한다.
HOLIDAYS = {
    "2026-12-25": "성탄절",
    "2027-01-01": "새해 첫날",
    "2027-02-06": "설 연휴", "2027-02-07": "설날", "2027-02-08": "설 연휴", "2027-02-09": "설 대체공휴일",
    "2027-03-01": "삼일절",
    "2027-05-01": "노동절", "2027-05-03": "노동절 대체공휴일",
    "2027-05-05": "어린이날", "2027-05-13": "부처님오신날",
    "2027-06-06": "현충일",
    "2027-07-17": "제헌절", "2027-07-19": "제헌절 대체공휴일",
    "2027-08-15": "광복절", "2027-08-16": "광복절 대체공휴일",
    "2027-09-14": "추석 연휴", "2027-09-15": "추석", "2027-09-16": "추석 연휴",
    "2027-10-03": "개천절", "2027-10-04": "개천절 대체공휴일",
    "2027-10-09": "한글날", "2027-10-11": "한글날 대체공휴일",
    "2027-12-25": "성탄절", "2027-12-27": "성탄절 대체공휴일",
}

# 음력 달이 시작하는 양력 날짜 (ICU의 한국 음력에서 뽑음). '윤'은 윤달.
LUNAR_MONTHS = [
    ("2026-10-11", "9"), ("2026-11-09", "10"), ("2026-12-09", "11"), ("2027-01-08", "12"), ("2027-02-07", "1"),
    ("2027-03-08", "2"), ("2027-04-07", "3"), ("2027-05-06", "4"), ("2027-06-05", "5"), ("2027-07-04", "6"),
    ("2027-08-02", "7"), ("2027-09-01", "8"), ("2027-09-30", "9"), ("2027-10-29", "10"), ("2027-11-28", "11"),
    ("2027-12-28", "12"), ("2028-01-27", "1"), ("2028-02-25", "2"), ("2028-03-26", "3"), ("2028-04-25", "4"),
    ("2028-05-24", "5"), ("2028-06-23", "윤5"), ("2028-07-22", "6"), ("2028-08-20", "7"), ("2028-09-19", "8"),
    ("2028-10-18", "9"), ("2028-11-16", "10"), ("2028-12-16", "11"), ("2029-01-15", "12"),
]


def today() -> date:
    return datetime.now(KST).date()


def lunar(d: date) -> tuple[str, int] | None:
    """(음력 달, 날). 표 밖이면 None."""
    iso = d.isoformat()
    if not LUNAR_MONTHS[0][0] <= iso < LUNAR_MONTHS[-1][0]:
        return None
    start, month = max(x for x in LUNAR_MONTHS if x[0] <= iso)
    return month, (d - date.fromisoformat(start)).days + 1


def ink(d: date) -> str:
    """일력 잉크: 일요일·공휴일 빨강, 토요일 파랑, 평일 검정."""
    if d.isoformat() in HOLIDAYS or d.weekday() == 6:
        return "red"
    return "blue" if d.weekday() == 5 else "black"


def opens(days: list[int], d: date) -> bool:
    """끝자리가 맞으면 장날. 31일은 1·6일장에 걸리지만 시장마다 달라서 화면에서 따로 알린다."""
    return d.day % 10 in days


def cycle_of(d: date) -> str:
    """그 날짜가 드는 장날 묶음."""
    return next(k for k, v in CYCLES.items() if d.day % 10 in v)


def turn(d: date, since: date = date(2026, 1, 1)) -> int:
    """그 묶음의 장날이 몇 번째 돌아온 것인가. 31일 다음이 1일일 때도 하나씩 늘어난다."""
    return sum(cycle_of(since + timedelta(days=i)) == cycle_of(d) for i in range((d - since).days))


def days_text(days: list[int]) -> str:
    """[2, 7] → '2·7일', [0, 5] → '5·10일', [4] → '4·14·24일'"""
    if len(days) == 1:
        return "·".join(str(days[0] + 10 * i) for i in range(3)) + "일"
    return "·".join(str(d or 10) for d in sorted(days, key=lambda x: x or 10)) + "일"


def month_days(days: list[int]) -> list[int]:
    """달력 반복에 넣을 날짜. 31일은 시장마다 달라 뺀다."""
    return [d for d in range(1, 31) if d % 10 in days]


def upcoming(days: list[int], start: date, count: int) -> list[date]:
    out, d = [], start
    while len(out) < count:
        if opens(days, d) and d.day != 31:
            out.append(d)
        d += timedelta(days=1)
    return out
