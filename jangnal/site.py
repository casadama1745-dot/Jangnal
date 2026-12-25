"""data/ 안의 파일로 정적 사이트(docs/)를 만든다. 네트워크는 쓰지 않는다."""

from __future__ import annotations

import json
import math
import random
import re
import shutil
import time
import zlib
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote, urlencode

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup, escape

from . import dates, og, say
from .goeul import load

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
GENRANK = "https://www.genrank.com/ko-kr"
DAYS_AHEAD = 70     # 앞으로 며칠 치 일력을 미리 만들까
DAYS_BEHIND = 3
NEARBY = 90         # 이보다 멀면 '가까운 고을'이라고 하지 않는다 (km). 제주와 울릉에서는 뭍이 나오지 않게
SIDO_ORDER = ["경기", "인천", "강원", "충북", "충남", "대전", "세종", "전북", "전남", "광주", "경북", "대구", "경남", "부산", "울산", "제주", "서울"]
SIDO_LONG = {"경기": "경기도", "강원": "강원특별자치도", "충북": "충청북도", "충남": "충청남도", "전북": "전북특별자치도", "전남": "전남광주통합특별시",
             "광주": "전남광주통합특별시", "경북": "경상북도", "경남": "경상남도", "제주": "제주특별자치도", "부산": "부산광역시", "대구": "대구광역시",
             "인천": "인천광역시", "울산": "울산광역시", "대전": "대전광역시", "세종": "세종특별자치시", "서울": "서울특별시"}
LUNAR_MONTH = {"1": "정월", "2": "이월", "3": "삼월", "4": "사월", "5": "오월", "6": "유월", "7": "칠월", "8": "팔월", "9": "구월",
               "10": "시월", "11": "동짓달", "12": "섣달"}
_ONES = ["", "하루", "이틀", "사흘", "나흘", "닷새", "엿새", "이레", "여드레", "아흐레"]
GOODS = {"농산물": "농산물", "축산물": "축산물", "수산물": "수산물", "가공식품": "가공식품", "의류/신발": "옷과 신발", "가정용품": "살림살이", "음식점업": "먹을거리"}
# 새 측정을 못 옮겼을 때 첫 화면에 적는 까닭. fetch.py가 data/status.json에 종류만 남긴다
TROUBLE = {"ok": "새 측정이 아직 끝나지 않았습니다.", "few": "새 측정의 답변이 너무 적어 세지 않았습니다.", "quota": "하루에 읽을 수 있는 양을 다 썼습니다.",
           "key": "GenRank.com이 읽기를 허락하지 않았습니다.", "busy": "GenRank.com이 제때 답하지 않았습니다."}
# 골프장이나 캠핑장처럼 한 가지만 묻는 분류. '왜 안 불렸나'의 근거로는 두루 묻는 말을 먼저 보인다
NARROW = re.compile(r"golf|campsites|accommodations|entertainment|sports|dining|shopping")
# 관광지 소개에 적힌 효능·최고 자랑은 확인할 수 없어 소개를 통째로 비운다
NOT_A_FACT = re.compile(r"효험|효능|치료|치유력|세계 최고|국내 최고|제일|최대|게르마늄")


def read(name: str, default=None):
    path = ROOT / "data" / name
    if default is not None and not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def km(a, b) -> float:
    (la1, lo1), (la2, lo2) = ((math.radians(x) for x in p) for p in (a, b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def lunar_text(d: date) -> str:
    """음력을 옛 일력처럼. 동짓달 열여드레"""
    got = dates.lunar(d)
    if not got:
        return ""
    month, day = got
    leap, month = ("윤", month[1:]) if month.startswith("윤") else ("", month)
    if day <= 10:
        name = "초" + ("열흘" if day == 10 else _ONES[day])
    elif day == 15:
        name = "보름"
    elif day < 20:
        name = "열" + _ONES[day - 10]
    elif day == 20:
        name = "스무날"
    elif day < 30:
        name = "스무" + _ONES[day - 20]
    else:
        name = "그믐"
    return f"{leap}{LUNAR_MONTH[month]} {name}"


def torn_edge(seed: str, width: int = 1000, depth: int = 16) -> str:
    """뜯긴 자국. 날짜마다 다르고, 같은 날짜면 늘 같다."""
    rnd = random.Random(seed)
    points, x = [], 0
    while x < width:
        points.append(f"{x} {rnd.randint(2, depth)}")
        x += rnd.choice((9, 14, 22, 31, 46))
    return "M0 0 L" + " L".join(points) + f" L{width} {rnd.randint(2, depth)} L{width} 0 Z"


def steady_cycle(seed: str) -> str:
    """날짜와 상관없는 쪽의 벽 색. 주소마다 늘 같은 색이라야 공유 그림이 날마다 바뀌지 않는다."""
    return list(dates.CYCLES)[zlib.crc32(seed.encode()) % len(dates.CYCLES)]


def swap(fresh: Path, live: Path) -> None:
    """다 만든 폴더를 제자리로. 윈도우에서는 백신이나 탐색기가 폴더를 잠깐 붙들 때가 있어 몇 번 다시 해 본다."""
    old = live.with_name(".old")
    for wait in (0, 0.5, 1, 2, 4):
        time.sleep(wait)
        try:
            shutil.rmtree(old, ignore_errors=True)
            if live.exists():
                live.replace(old)
            fresh.replace(live)
            shutil.rmtree(old, ignore_errors=True)
            return
        except OSError:
            if not live.exists() and old.exists():
                old.replace(live)
    shutil.copytree(fresh, live, dirs_exist_ok=True)  # 끝내 안 놓아 주면 위에 덮어쓴다
    shutil.rmtree(fresh, ignore_errors=True)


def hand_circle(seed: str) -> str:
    """손으로 친 동그라미. 끝이 살짝 어긋난다. (100×100 칸)"""
    rnd = random.Random(seed)
    turn, points = rnd.uniform(-2.4, -1.6), []
    for i in range(15):
        a = turn + i * (2 * math.pi * 1.09) / 14
        r = 42 + rnd.uniform(-2.5, 2.5) + i * 0.25
        points.append((50 + r * math.cos(a) * 1.04, 50 + r * math.sin(a) * 0.95))
    d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for i in range(1, len(points) - 1):
        mx, my = (points[i][0] + points[i + 1][0]) / 2, (points[i][1] + points[i + 1][1]) / 2
        d += f" Q{points[i][0]:.1f} {points[i][1]:.1f} {mx:.1f} {my:.1f}"
    return d


class Site:
    # 약속장에서 고를 수 있는 시각. (주소에 적는 값, 화면에 적는 말)
    MEET_TIMES = [("0900", "오전 9시"), ("1000", "오전 10시"), ("1100", "오전 11시"), ("1200", "낮 12시"), ("1300", "오후 1시"), ("1400", "오후 2시")]

    def __init__(self, base_url: str = "", repo_url: str = "", today: date | None = None, note: str = ""):
        self.base_url = base_url.rstrip("/") + "/" if base_url else ""
        self.repo_url = repo_url
        self.note = note
        self.today = today or dates.today()
        self.g = read("genrank.json")
        self.m = read("markets.json")
        self.w = read("walks.json")
        self.deploy = read("deploy.json", {})  # tools/check_deploy.py가 배포한 주소를 연 결과
        self.phone = read("phone.json", {"rows": []})  # tools/measure_phone.py가 잰 휴대폰 첫 화면
        self.towns = load()
        self.goeul = [t for t in self.towns.values() if t.kind != "도시"]  # 시·군 159곳
        self.stat = self.g["towns"]
        self.center = self.m["centers"]
        self.fixed, self.daily = defaultdict(list), defaultdict(list)
        for m in self.m["markets"]:
            (self.fixed if m["days"] else self.daily)[m["town"]].append(m)
        self.near = self._near()
        self.talk_rare = self.g["pool"]["market_talk"] <= self.g["pool"]["answers"] / 20
        self._week()
        self.tell = say.Teller(self.g, self.towns, self.near, self.fresh)
        self._quiet()
        self.notice = self._notice()
        self.names = self.g["names"]
        self.name_slug = {x["name"]: x["slug"] for x in self.names}
        self.names_of, self.names_in = defaultdict(list), defaultdict(list)
        for x in self.names:
            for t in x["towns"]:
                self.names_of[t].append(x)
            for q, who in x["asked"].items():
                self.names_in[q].append((x, len(who)))
        self.qs = {q["slug"]: q for q in self.g["questions"]}
        self.cat = {c["key"]: c["name"] for c in self.g["categories"]}
        self.leads = self._leads()
        self.pages: list[str] = []
        self.titles: set[str] = set()
        self.env = self._env()

    # ── 이번 주가 어떤 주인가 ──

    def _week(self) -> None:
        """측정은 일요일마다 하고 월요일 새벽에 읽는다. 여드레가 지나도 새것이 없으면 '이번 주'라고 하지 않는다."""
        self.status = read("status.json", {"result": "ok"})
        self.late = (self.today - date.fromisoformat(self.g["week_start"])).days >= 8
        self.empty = self.status["result"] == "none" and self.status.get("week", "") > self.g["week_start"]
        self.fresh = not (self.late or self.empty)

    def _notice(self) -> dict | None:
        """첫 화면 맨 위에 적을 말. 보통 때는 없다.

        none   셀 답변이 한 건도 없는 주: 0번 고을을 권하지 않는다
        late   새 측정을 못 옮김: 지난번에 센 것이라고 밝히고 그대로 보인다
        few    0번 고을이 너무 적은 주: 적게 불린 고을까지 넓혀 권한다"""
        last = say.korean_day(self.g["week_start"])
        if self.empty:
            return {"kind": "none", "head": "이번 주에는 셀 답변이 없습니다.",
                    "body": f"{say.korean_day(self.status['week'])} 주 측정에서 AI 답변을 한 건도 받지 못했습니다. 그래서 0번인 고을을 권하지 않고, 그날 서는 장만 보여 줍니다. "
                            f"마지막으로 센 주는 {self.g['week_start'][:4]}년 {last} 주(답변 {say.comma(self.g['pool']['answers'])}건)입니다."}
        if self.late:
            return {"kind": "late", "head": "새 측정을 아직 못 옮겼습니다.",
                    "body": f"{TROUBLE.get(self.status['result'], TROUBLE['busy'])} 지금 보이는 횟수는 {last} 주에 센 것이고, 장날은 그대로입니다. 내일 새벽에 다시 읽습니다."}
        if self.scarce:
            n = len(self.zero)
            if not n:
                return {"kind": "few", "head": f"이번 주에는 시·군 {len(self.goeul)}곳이 모두 한 번 이상 불렸습니다.",
                        "body": f"그래서 가장 적게 불린 고을({self.most}번까지)을 권합니다. 횟수는 고을마다 적어 두었습니다."}
            return {"kind": "few", "head": f"이번 주에는 0번인 고을이 {n}곳뿐입니다.",
                    "body": f"그것만으로는 권할 곳이 없는 장날이 생겨서, {self.most}번까지 불린 고을도 함께 권합니다. 횟수는 고을마다 적어 두었습니다."}
        return None

    # ── 계산 ──

    def _near(self) -> dict[str, tuple[str, int]]:
        """고을마다, 45km 안에서 가장 많이 불린 이웃 하나. 10번도 안 불린 이웃과는 견줘 봐야 싱거워서 넣지 않는다.

        서울·부산 같은 큰 도시는 '서울에서 두 시간'처럼 떠나는 곳으로 적힐 때가 많아 견주지 않는다."""
        out = {}
        for t in self.goeul:
            around = []
            for o in self.goeul:
                n = self.stat[o.id]["called"]
                if o.id != t.id and n >= max(10, self.stat[t.id]["called"] * 2 + 1) and {t.id, o.id} <= self.center.keys():
                    around.append((-n, km(self.center[t.id], self.center[o.id]), o.id))
            best = min((x for x in around if x[1] <= 45), default=None)
            if best:
                out[t.id] = (best[2], round(best[1]))
        return out

    def _quiet(self) -> None:
        """권할 고을. 보통은 이번 주 답변에 이름이 한 번도 안 나온 곳(0번)이고, 그것만으로는 권할 곳이 없는 장날이 생기면 적게 불린 곳까지 넓힌다.
        셀 답변이 한 건도 없는 주에는 아무 고을도 '안 불렸다'고 하지 않는다."""
        def every_day(ids) -> bool:
            return {n for t in ids for m in self.fixed[t] for n in m["days"]} == set(range(10))

        with_market = [t.id for t in self.goeul if self.fixed.get(t.id)]
        self.zero = [t.id for t in self.goeul if not self.stat[t.id]["called"]]
        self.month = [t for t in self.zero if self.tell.month(t)]  # 그 가운데 4주 내내 0번
        self.most, self.quiet = 0, {t for t in with_market if t in self.zero}
        self.scarce = not self.empty and not every_day(self.quiet)
        if self.scarce:
            for self.most in sorted({self.stat[t]["called"] for t in with_market}):
                self.quiet = {t for t in with_market if self.stat[t]["called"] <= self.most}
                if every_day(self.quiet):
                    break
        when, how = self.tell.week_word, "거의" if self.scarce else "한 번도"
        self.quiet_word, self.quiet_word_passive = f"{when}에 {how} 안 부른", f"{when}에 {how} 안 불린"
        self.pickable = set(self.fixed) if self.empty else self.quiet  # 일력에 걸 수 있는 고을
        self.often = {t for t, _ in Counter({t.id: self.stat[t.id]["called"] for t in self.goeul}).most_common(20) if self.stat[t]["called"]}

    def boldness(self, n: int) -> int:
        """이름판의 굵기. 0번이 0(가장 진함)이고, 나머지는 그 주에 불린 고을 가운데 몇째인지로 1~4."""
        if n == 0:
            return 0
        some = sorted(self.stat[t.id]["called"] for t in self.goeul if self.stat[t.id]["called"])
        place = sum(x < n for x in some) / len(some)
        return 1 + sum(place >= line for line in (0.25, 0.5, 0.8))

    def _leads(self) -> dict[date, str]:
        """날짜마다 맨 앞에 걸 고을. 그날 서는 곳 가운데 걸린 지 가장 오래된 고을이고, 비기면 4주 내내 0번인 고을이 먼저다.
        다른 질문에서라도 불린 고을은 뒤로 미룬다.

        오늘이 아니라 정해진 날부터 차례를 매겨야 내일 다시 만들어도 같은 날짜에 같은 고을이 걸린다."""
        out, shown, d = {}, {}, date(2026, 12, 1)
        while d <= self.today + timedelta(days=DAYS_AHEAD):
            ids = [r["id"] for r in self._open(d) if r["id"] in self.pickable]
            ids = [t for t in ids if self.empty or not say.other_way(self.stat[t])] or ids
            if ids:
                k = dates.turn(d) % len(ids)
                out[d] = min(ids[k:] + ids[:k], key=lambda t: (shown.get(t, date.min), t not in self.month))
                shown[out[d]] = d
            d += timedelta(days=1)
        return out

    def rows(self, d: date) -> list[dict]:
        """그날 장이 서는 고을. 맨 앞은 그날 걸 고을."""
        rows = self._open(d)
        return sorted(rows, key=lambda r: r["id"] != self.leads.get(d))

    def _open(self, d: date) -> list[dict]:
        """그날 장이 서는 고을. 0번인 곳 먼저(4주 내내 0번이 맨 앞), 그다음 적게 불린 순, 같으면 오래된 장 먼저."""
        out = []
        for tid, items in self.fixed.items():
            open_now = [m for m in items if dates.opens(m["days"], d)]
            if not open_now:
                continue
            open_now.sort(key=lambda m: m["since"] or 9999)
            spot = next(([m["lat"], m["lng"]] for m in open_now if m["lat"]), self.center.get(tid))
            s = self.stat[tid]
            row = {"id": tid, "label": self.towns[tid].label, "sido": self.towns[tid].sido, "markets": open_now, "since": open_now[0]["since"], "spot": spot,
                   "meet": f"meet/{open_now[0]['id']}/#{dates.upcoming(open_now[0]['days'], max(d, self.today), 1)[0]}"}
            if self.empty:  # 셀 답변이 없는 주. 횟수도 0번도 말하지 않는다
                row |= {"called": None, "quiet": False, "often": False, "month": False, "way": None, "proof": None, "line": self.about(open_now[0])}
            else:
                row |= {"called": s["called"], "quiet": tid in self.quiet, "often": tid in self.often, "month": tid in self.month, "way": say.other_way(s),
                        "proof": self.proof(tid), "line": self.tell.line(tid)}
            out.append(row)
        out.sort(key=lambda r: (not r["quiet"], r["called"] or 0, not r["month"], r["since"] or 9999, r["id"]))
        return out

    def about(self, m: dict) -> str:
        """횟수를 말할 수 없는 주에 대신 적는 장 소개."""
        bits = [f"{m['since']}년에 연 장입니다." if m["since"] else "", f"점포 {m['shops']}곳이 있습니다." if m["shops"] else ""]
        return " ".join(b for b in bits if b) or f"{dates.days_text(m['days'])}에 서는 장입니다."

    def next_days(self, tid: str, count: int, start: date | None = None) -> list[dict]:
        """고을의 다음 장날들. 같은 날 서는 장은 묶고, 오래된 장을 앞에 적는다."""
        start, found = start or self.today, defaultdict(list)
        for m in sorted(self.fixed.get(tid, []), key=lambda m: m["since"] or 9999):
            for d in dates.upcoming(m["days"], start, count):
                found[d].append(m)
        return [{"date": d, "markets": found[d]} for d in sorted(found)[:count]]

    def next_line(self, tid: str, distance: float | None = None) -> dict:
        """'이어지는 장날' 한 줄: 이 고을에 다음으로 서는 장."""
        c = self.next_days(tid, 1)[0]
        return {"id": tid, "label": self.towns[tid].label, "date": c["date"], "markets": c["markets"], "km": round(distance) if distance else None,
                "called": None if self.empty else self.stat[tid]["called"], "meet": f"meet/{c['markets'][0]['id']}/#{c['date']}"}

    def nearest(self, tid: str, count: int) -> list[dict]:
        """5일장이 없는 고을(서울, 과천…)에서 가장 가까운 장들."""
        if tid not in self.center:
            return []
        near = sorted((km(self.center[tid], self.center[o]), o) for o in self.fixed if o in self.center and o != tid)
        return [self.next_line(o, d) for d, o in near[:count] if d <= NEARBY]

    def famous(self, count: int = 8) -> list[dict]:
        """AI가 자주 부른 이름과, 그 고을에 다음으로 서는 장. 한 고을에서 하나씩. 여러 고을에 걸친 산은 가장 안 불린 고을로 잇는다."""
        out, seen = [], set()
        for x in self.names:
            t = min((t for t in x["towns"] if self.fixed.get(t)), key=lambda t: (self.stat[t]["called"], t), default=None)
            if t and t not in seen:
                seen.add(t)
                out.append({**self.next_line(t), "name": x})
            if len(out) == count:
                break
        return out

    def calendar(self, tid: str, months: int = 3) -> list[dict]:
        """동그라미 친 작은 달력."""
        out, first = [], self.today.replace(day=1)
        for _ in range(months):
            after = (first + timedelta(days=32)).replace(day=1)
            cells = [None] * ((first.weekday() + 1) % 7)
            d = first
            while d < after:
                hit = [m for m in self.fixed.get(tid, []) if dates.opens(m["days"], d) and d.day != 31]
                cells.append({"date": d, "ink": dates.ink(d), "names": [m["name"] for m in hit],
                              "circle": hand_circle(f"{tid}{d}") if hit else "", "past": d < self.today})
                d += timedelta(days=1)
            out.append({"first": first, "cells": cells})
            first = after
        return out

    def asked(self, tid: str, count: int = 4) -> list[dict]:
        """이 고을을 찾아본 질문 가운데 보여 줄 것. 이웃이 불린 질문 가운데 두루 묻는 말, 고을이 많이 나온 것 먼저."""
        other = self.near.get(tid, (None,))[0]
        qs = [q for q in self.g["questions"] if q["towns"]]
        qs.sort(key=lambda q: (other not in q["towns"], bool(NARROW.search(q["category"] or "")), -sum(q["towns"].values()), q["slug"]))
        out, seen = [], Counter()
        for q in qs:
            if seen[q["category"]] >= 2:
                continue
            seen[q["category"]] += 1
            out.append(q)
            if len(out) == count:
                break
        return out

    def proof(self, tid: str) -> dict:
        """횟수 옆에 달 근거 질문. 불린 고을은 불린 답이 있는 질문, 안 불린 고을은 이웃이 대신 불린 질문."""
        s = self.stat[tid]
        return self.qs[s["evidence"][0]["q"]] if s["evidence"] else self.asked(tid, 1)[0]

    def neighbors(self, tid: str, count: int = 5) -> list[dict]:
        """가까운 0번 고을."""
        if tid not in self.center or self.empty:
            return []
        near = sorted((km(self.center[tid], self.center[o]), o) for o in self.quiet if o != tid and o in self.center)
        return [{"id": o, "label": self.towns[o].label, "km": round(d), "next": self.next_days(o, 1)[0]} for d, o in near[:count] if d <= NEARBY]

    def day_words(self, tid: str) -> str:
        """고을의 장날 끝자리를 겹치지 않게. '1·6일 / 2·7일'"""
        items = sorted(self.fixed.get(tid, []), key=lambda m: m["days"][0] or 10)
        return " / ".join(dict.fromkeys(dates.days_text(m["days"]) for m in items))

    def market_name(self, t, m: dict) -> str:
        """고을을 붙인 장 이름. '울진 울진바지게시장'이나 '함양 지리산함양시장'이 되지 않게 겹치는 말은 하나만."""
        if t.name in m["name"]:
            return t.label.removesuffix(t.name) + m["name"]
        return f"{t.label} {m['name']}"

    def google_day(self, t, coming: dict) -> str:
        """구글 캘린더에 그날 하루를 넣는 주소."""
        d, m = coming["date"], coming["markets"][0]
        return "https://calendar.google.com/calendar/render?" + urlencode({
            "action": "TEMPLATE", "text": f"{self.market_name(t, m)} 가는 날", "dates": f"{d:%Y%m%d}/{d + timedelta(days=1):%Y%m%d}",
            "location": m["address"], "details": f"{self.tell.line(t.id)} 명절이나 궂은 날에는 장이 쉴 수 있으니 확인하고 가기."})

    def google_meet(self, t, m: dict, d: date, at: str = "1000") -> str:
        """약속장: 만날 시각과 시장 입구를 담아 구글 캘린더에 넣는 주소. 시각을 바꾸면 화면에서 다시 만든다."""
        call, hour = self.market_name(t, m), int(at[:2])
        return "https://calendar.google.com/calendar/render?" + urlencode({
            "action": "TEMPLATE", "text": f"둘이 {call} 가기", "dates": f"{d:%Y%m%d}T{at}00/{d:%Y%m%d}T{hour + 2:02d}{at[2:]}00", "ctz": "Asia/Seoul",
            "location": f"{m['address']} ({call} 입구)", "details": f"{call} 입구에서 만나기. 명절이나 궂은 날에는 장이 쉴 수 있으니 전날 확인하기."})

    def map_link(self, t, m: dict) -> str:
        call = self.market_name(t, m)
        return f"https://map.kakao.com/link/map/{quote(call)},{m['lat']},{m['lng']}" if m["lat"] else f"https://map.kakao.com/link/search/{quote(m['address'])}"

    def road_link(self, t, m: dict) -> str:
        call = self.market_name(t, m)
        return f"https://map.kakao.com/link/to/{quote(call)},{m['lat']},{m['lng']}" if m["lat"] else f"https://map.kakao.com/link/search/{quote(m['address'])}"

    def goods(self, m: dict) -> str:
        """파는 것. '근린생활서비스'처럼 장바구니에 담을 수 없는 업종은 뺀다."""
        return ", ".join(GOODS[g] for g in m["goods"] if g in GOODS)

    has_tail = staticmethod(say.has_tail)

    def facts(self) -> dict:
        """세어 보니 나온 것. 근거가 모자란 항목은 비워서 화면에 안 나오게 한다."""
        called = {t.id: self.stat[t.id]["called"] for t in self.goeul}
        total = sum(called.values())
        top = Counter(called).most_common(5)
        zero_with = [t for t in self.zero if self.fixed.get(t)]
        old = [m for v in self.fixed.values() for m in v if m["since"] and m["since"] <= self.today.year - 100]
        old_zero = sorted((m for m in old if m["town"] in self.zero), key=lambda m: m["since"])
        hills = defaultdict(list)
        for t in self.zero:
            for word, n in self.stat[t]["shared"].items():
                if n >= 3 and word in self.towns[t].shared:
                    hills[(word, n)].append(t)
        ways = [(t, say.other_way(self.stat[t])) for t in self.zero if say.other_way(self.stat[t])]
        by_ai = [(self.tell.model_name[m["id"]], sum(self.stat[t]["by_model"].get(m["id"], 0) > 0 for t in called)) for m in self.g["models"]]
        weeks = sorted(read("history.json")["weeks"].items()) if (ROOT / "data" / "history.json").exists() else []
        fresh = []
        if len(weeks) >= 2 and abs(weeks[-1][1].get("read", 0) - weeks[-2][1].get("read", 0)) <= weeks[-1][1].get("read", 0) / 10:  # 질문이 크게 늘거나 준 주와는 견주지 않는다
            before = set().union(*(set(w["called"]) for _, w in weeks[:-1]))
            fresh = [t.id for t in self.goeul if t.id in weeks[-1][1]["called"] and t.id not in before]
        return {
            "total": len(self.goeul),
            "zero": self.zero,
            "zero_with_market": zero_with,
            "zero_markets": sum(len(self.fixed[t]) for t in zero_with),
            "month": self.month,
            "markets": sum(len(v) for v in self.fixed.values()),
            "talk": self.g["pool"]["market_talk"],
            "talk_rare": self.talk_rare,
            "talk_by": self.talk_by(),
            "top": top,
            "top_share": round(100 * sum(n for _, n in top) / total) if total else 0,
            "old": len(old),
            "old_zero": old_zero,
            "hills": sorted(hills.items(), key=lambda x: -x[0][1])[:3],
            "ways": sorted(ways, key=lambda x: -x[1]["ask"]["n"]),
            "by_ai": sorted(by_ai, key=lambda x: -x[1]),
            "by_all": sum(all(self.stat[t]["by_model"].values()) for t in called),
            "fresh": fresh[:8],
            "only_marks": sorted((t.id for t in self.goeul if self.stat[t.id]["called"] and not self.stat[t.id]["by_name"]), key=lambda t: -called[t]),
            "weeks": len(weeks),
        }

    def talk_by(self) -> list[tuple[dict, str]]:
        """5일장을 말한 답이 어떤 질문의, 어느 AI의 것인지. (질문, 'Claude와 구글 AI 개요')"""
        who = defaultdict(list)
        for e in self.g["market_talk"]:
            who[e["q"]].append(self.tell.model_name[e["m"]])
        return [(self.qs[q], ", ".join(names)) for q, names in who.items()]

    # ── 틀 ──

    def _env(self) -> Environment:
        env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html", "xml"]),
                          undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
        env.filters.update(
            comma=say.comma,
            josa=say.josa,
            md=lambda d: f"{d.month}월 {d.day}일",
            wd=lambda d: dates.WEEKDAYS[d.weekday()],
            days=dates.days_text,
            address=lambda s: Markup(re.sub(r"(\d+-\d+)", r'<span class="nb">\1</span>', str(escape(s)))),  # 번지가 '1049- / 90'으로 갈리지 않게
            j=lambda v: Markup(json.dumps({k: x for k, x in v.items() if x is not None}, ensure_ascii=False).replace("</", "<\\/")),
        )
        env.globals.update(
            site=self, g=self.g, towns=self.towns, stat=self.stat, tell=self.tell, dates=dates, GENRANK=GENRANK,
            CYCLES=dates.CYCLES, ink=dates.ink, lunar_text=lunar_text, torn_edge=torn_edge, holidays=dates.HOLIDAYS,
            timedelta=timedelta, SIDO_LONG=SIDO_LONG, ai=self.tell.ai, week=self.g["week_start"],
            wk=Markup('<time datetime="{0}">{0}</time>').format(self.g["week_start"]),
        )
        return env

    def write(self, path: str, template: str, *, title: str, description: str, image: str, index: bool = True, **ctx) -> None:
        if title in self.titles:  # 글이 같은 질문이 두 분류에 있을 때
            title = f"{title} ({path.strip('/').split('/')[-1]})"
        self.titles.add(title)
        depth = path.count("/")
        root = "../" * depth
        canonical = self.base_url + quote(path) if self.base_url else ""
        page = {"path": path, "title": title, "description": description, "canonical": canonical, "index": index,
                "image": (self.base_url or root) + "og/" + quote(image)}
        html = self.env.get_template(template).render(page=page, root=root, **ctx)
        head, tag, body = html.partition("<body")
        html = head + tag + body.replace("한 번도", "한&nbsp;번도")  # '한 / 번도'로 줄이 갈리지 않게
        target = self.out / path / "index.html" if path == "" or path.endswith("/") else self.out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(re.sub(r"\n\s*\n+", "\n", html), encoding="utf-8", newline="\n")
        if index:
            self.pages.append(path)

    # ── 페이지 ──

    def build(self) -> None:
        """옆 폴더에 다 만든 뒤 docs/와 바꿔치기한다. 만들다 멈춰도 예전 사이트가 남는다."""
        self.out = ROOT / ".build"
        if self.out.exists():
            shutil.rmtree(self.out)
        shutil.copytree(ROOT / "static", self.out / "static")
        (self.out / ".nojekyll").write_text("", encoding="utf-8", newline="\n")
        self.art = og.Artist(ROOT / "assets" / "og-fonts", self.out / "og", self.g["sample"])
        for size in (180, 512):
            self.art.icon(self.out / "static" / f"icon-{size}.png", size)
        self.day_pages()
        self.town_pages()
        self.cycle_pages()
        self.question_pages()
        self.name_pages()
        self.meet_pages()
        self.page_unnamed()
        self.page_method()
        self.page_look()
        self.page_404()
        self.calendars()
        self.robots()
        self.art.finish()
        swap(self.out, OUT)

    def day_context(self, d: date) -> dict:
        rows = self.rows(d)
        sat = self.today + timedelta(days=(5 - self.today.weekday()) % 7)
        return {"d": d, "rows": rows, "pick": rows[0], "cycle": dates.cycle_of(d), "quiet_rows": [r for r in rows if r["quiet"]],
                "some_rows": [r for r in rows if not r["quiet"] and not r["often"]], "often_rows": [r for r in rows if r["often"] and not r["quiet"]],
                "prev": d - timedelta(days=1), "next": d + timedelta(days=1), "sat": sat,
                "sun": self.today if self.today.weekday() == 6 else sat + timedelta(days=1),
                "first_word": self.quiet_word if any(r["quiet"] for r in rows) else f"{self.tell.week_word}에 적게 부른",
                "first": self.today - timedelta(days=DAYS_BEHIND), "last": self.today + timedelta(days=DAYS_AHEAD)}

    def day_pages(self) -> None:
        for i in range(-DAYS_BEHIND, DAYS_AHEAD + 1):
            d = self.today + timedelta(days=i)
            ctx = self.day_context(d)
            pick, when = ctx["pick"], f"{d.month}월 {d.day}일 {dates.WEEKDAYS[d.weekday()]}요일"
            self.art.day(f"day-{d}.png", d, pick, dates.ink(d), ctx["cycle"], dates.days_text(list(dates.CYCLES[ctx["cycle"]])))
            order = "" if self.empty else f" AI {self.tell.ai}이 {ctx['first_word']} 고을부터 보여 줍니다."
            self.write(f"day/{d}/", "day.html", title=f"{when} 5일장: {pick['label']} {pick['markets'][0]['name']} 등 {len(ctx['rows'])}개 고을",
                       description=f"{when}에 장이 서는 고을 {len(ctx['rows'])}곳.{order} {pick['label']}: {pick['line']}",
                       image=f"day-{d}.png", home=False, **ctx)
        ctx = self.day_context(self.today)
        self.art.home("home.png", self.quiet_word, self.empty)
        about = f"{self.notice['head']} 오늘 전국에 서는 5일장을 하루 한 장씩 뜯어 보는 일력입니다." if self.empty else f"AI {self.tell.ai}이 {self.quiet_word} 고을 가운데 그날 5일장이 서는 곳을 하루 한 장씩 뜯어 보는 일력입니다."
        self.write("", "day.html", title="가는 날이 장날: AI가 안 부른 고을의 5일장 일력", description=about,
                   image="home.png", home=True, facts=self.facts(), famous=self.famous(), **ctx)

    def town_pages(self) -> None:
        order = [t for t in self.towns.values() if t.id in self.center or t.kind != "도시"]
        for t in order:
            fixed = sorted(self.fixed.get(t.id, []), key=lambda m: (m["days"][0] or 10, m["name"]))
            s, coming = self.stat[t.id], self.next_days(t.id, 5)
            day_words = self.day_words(t.id)
            cycle = dates.cycle_of(coming[0]["date"]) if coming else "3-8"
            walks = self.w["towns"].get(t.id, {"walks": [], "sights": []})
            for x in walks["sights"]:
                if NOT_A_FACT.search(x["about"]):
                    x["about"] = ""
            title = f"{t.label} 5일장 날짜 {day_words}" if fixed else f"{t.label} 전통시장"
            called = f"{self.tell.week_word} AI {self.tell.ai}이 {say.josa(t.label, '을/를')} 부른 횟수 {s['called']}번"
            self.art.town(f"town-{t.id}.png", t.label, s["called"], day_words, steady_cycle(t.id), bool(fixed))
            self.write(f"town/{t.id}/", "town.html", title=f"{title} | 가는 날이 장날",
                       description=(f"{t.label} 장날은 {day_words}입니다. " if fixed else f"{t.label}에는 5일장이 없고 날마다 여는 시장이 있습니다. ")
                       + f"{called}. {self.tell.line(t.id)}",
                       image=f"town-{t.id}.png", t=t, s=s, fixed=fixed, daily=self.daily.get(t.id, []), coming=coming, cycle=cycle,
                       months=self.calendar(t.id) if fixed else [], walks=walks, asked=self.asked(t.id), neighbors=self.neighbors(t.id),
                       near=self.near.get(t.id), day_words=day_words, region=self.g["regions"].get(t.id), full=self.full_name(t),
                       names=[(x, x["n"]) for x in self.names_of[t.id]])

    def full_name(self, t) -> str:
        return SIDO_LONG[t.sido] if t.kind == "도시" else f"{SIDO_LONG[t.sido]} {t.full}"

    def cycle_pages(self) -> None:
        for key, pair in dates.CYCLES.items():
            groups = defaultdict(list)
            for tid, items in self.fixed.items():
                hit = [m for m in items if set(m["days"]) & set(pair)]
                if hit:
                    t = self.towns[tid]
                    groups[t.sido].append({"id": tid, "label": t.label, "markets": hit, "called": self.stat[tid]["called"], "quiet": tid in self.quiet, "proof": self.proof(tid)})
            for v in groups.values():
                v.sort(key=lambda r: (r["called"], r["label"]))
            ordered = [(s, groups[s]) for s in SIDO_ORDER if s in groups]
            words, n = dates.days_text(list(pair)), sum(len(r["markets"]) for v in groups.values() for r in v)
            self.art.cycle(f"cycle-{key}.png", words, n, key)
            self.write(f"cycle/{key}/", "cycle.html", title=f"{words} 5일장 전국 {n}곳 | 가는 날이 장날",
                       description=f"끝자리가 {words}인 날 서는 전국 5일장 {n}곳을 시도별로 모았습니다. AI가 부른 횟수를 함께 적었습니다.",
                       image=f"cycle-{key}.png", cycle=key, words=words, groups=ordered, n=n,
                       coming=dates.upcoming(list(pair), self.today, 6))

    def question_pages(self) -> None:
        by_cat = defaultdict(list)
        for q in self.g["questions"]:
            by_cat[q["category"]].append(q)
        soon = []
        for d in (self.today + timedelta(days=i) for i in range(5)):
            soon += [{**r, "date": d, "km": None} for r in self.rows(d) if r["quiet"] and r["id"] not in {x["id"] for x in soon}][:2]
        for q in self.g["questions"]:
            named = [(t, n) for t, n in q["towns"].items() if self.towns[t].kind != "도시"]
            top = ", ".join(self.towns[t].label for t, _ in named[:4])
            self.art.question(f"q-{q['slug']}.png", q["text"], len(named), steady_cycle(q["slug"]))
            self.write(f"q/{q['slug']}/", "question.html", title=f"“{q['text']}” AI가 부른 고을 {len(named)}곳 | 가는 날이 장날",
                       description=f"AI {self.tell.ai}에게 “{q['text']}”라고 물었을 때 나온 고을은 {top or '없었습니다'}. 안 나온 고을 가운데 곧 장이 서는 곳도 함께 봅니다.",
                       image=f"q-{q['slug']}.png", q=q, named=named, soon=soon, cycle=steady_cycle(q["slug"]),
                       category=q["category"], siblings=[x for x in by_cat[q["category"]] if x is not q][:6],
                       names=sorted(self.names_in[q["slug"]], key=lambda x: (-x[1], -x[0]["n"], x[0]["slug"])))
        for key, qs in by_cat.items():
            if not key:
                continue
            total = Counter()
            for q in qs:
                total.update({t: n for t, n in q["towns"].items() if self.towns[t].kind != "도시"})
            name = self.cat.get(key, key)
            missing = [t.id for t in self.goeul if t.id not in total]
            inside = Counter()
            for q in qs:
                inside.update({x["slug"]: n for x, n in self.names_in[q["slug"]]})
            by_slug = {x["slug"]: x for x in self.names}
            self.art.question(f"c-{key}.png", f"{name}: AI가 부른 고을", len(total), steady_cycle(key))
            self.write(f"c/{key}/", "category.html", title=f"{name} 질문에서 AI가 부른 고을 {len(total)}곳, 안 부른 고을 {len(missing)}곳 | 가는 날이 장날",
                       description=f"GenRank.com의 '{name}' 분류 질문 {len(qs)}개에 AI가 부른 고을 {len(total)}곳과, 안 부른 고을 {len(missing)}곳입니다.",
                       names=[(by_slug[s], n) for s, n in inside.most_common()],
                       image=f"c-{key}.png", key=key, name=name, qs=sorted(qs, key=lambda q: -sum(q["towns"].values())), total=total.most_common(), missing=missing,
                       cycle=steady_cycle(key))
        cats = [(self.cat.get(k, k or "그 밖"), k, v) for k, v in sorted(by_cat.items(), key=lambda x: -len(x[1]))]
        self.art.question("q.png", f"AI {self.tell.ai}에게 물은 말 {len(self.qs)}가지", sum(1 for t in self.goeul if self.stat[t.id]["called"]), "5-10")
        self.write("q/", "questions.html", title=f"AI {self.tell.ai}에게 갈 곳을 물은 말 {len(self.qs)}가지 | 가는 날이 장날",
                   description=f"고을 이름을 세는 데 쓴 GenRank.com 질문 {len(self.qs)}가지를 분류별로 모았습니다. 누르면 그 답에서 불린 고을을 볼 수 있습니다.",
                   image="q.png", cats=cats, cycle="5-10")

    def name_pages(self) -> None:
        """답에 나온 이름(명소·브랜드)마다 한 쪽. 어느 질문에서 불렸는지와, 그 고을에 서는 장으로 잇는다."""
        for x in self.names:
            own = [t for t in x["towns"] if self.fixed.get(t)]
            days = sorted((self.next_line(t) for t in own), key=lambda y: (y["date"], y["called"] or 0)) or self.nearest(x["towns"][0], 3)
            labels = [self.towns[t].label for t in x["towns"]]
            place = f"{', '.join(labels)}에{'도' if len(labels) == 1 else ''} 걸쳐 있습니다." if x["spread"] else f"{', '.join(labels)}에 있습니다."
            quiet = [self.next_line(n["id"], n["km"]) for n in self.neighbors(x["towns"][0], 4) if n["id"] not in x["towns"] and not self.stat[n["id"]]["called"]][:3]
            asked = [(self.qs[q], [self.tell.model_name[m] for m in who]) for q, who in x["asked"].items()]
            tail = f"{days[0]['label']} 장날 {self.day_words(days[0]['id'])}" if days else "가까운 장날"
            image = f"e-{zlib.crc32(x['slug'].encode()):08x}.png"  # 파일 이름이 길어지지 않게
            self.art.name(image, x["name"], x["n"], tail, steady_cycle(x["slug"]))
            self.write(f"e/{x['slug']}/", "name.html", title=f"{x['name']}: AI가 {x['n']}번 부른 이름, {tail} | 가는 날이 장날",
                       description=f"{self.tell.week_word} AI 답변 {say.comma(self.g['pool']['answers'])}건 가운데 {x['n']}건이 {say.josa(x['name'], '을/를')} 댔습니다. {place} 어느 질문에서 불렸는지와 이어지는 5일장 날짜를 봅니다.",
                       image=image, x=x, place=place, asked=asked, own=own, days=days, coming=self.next_days(own[0], 5) if len(own) == 1 else [], quiet=quiet, cycle=steady_cycle(x["slug"]),
                       siblings=[(y, y["n"]) for y in self.names_of[x["towns"][0]] if y is not x])
        groups = []
        for sido in SIDO_ORDER:
            mine = [(x, x["n"]) for x in self.names if self.towns[x["towns"][0]].sido == sido]
            if mine:
                groups.append((sido, [y for y in mine if y[1] > 1], [y for y in mine if y[1] == 1]))
        self.art.question("e.png", "AI가 부른 이름, 그 고을에 서는 장", len(self.names), "1-6", "불린 이름", "개")
        self.write("e/", "names.html", title=f"AI가 부른 명소·브랜드 {say.comma(len(self.names))}개와 그 고을 장날 | 가는 날이 장날",
                   description=f"AI {self.tell.ai}이 {self.tell.week_word} 답변에서 댄 명소와 브랜드 {say.comma(len(self.names))}개를 시도별로 모았습니다. 누르면 어느 질문에서 불렸는지와 그 고을 5일장 날짜가 나옵니다.",
                   image="e.png", groups=groups, cycle="1-6")

    def meet_pages(self) -> None:
        """장마다 약속장 한 쪽. 앞으로 설 장날이 종이 한 장씩 들어 있고, 주소 끝의 날짜(#2026-12-26)로 그 장이 펼쳐진다.
        일력을 만들어 둔 날까지는 모두 넣고, 그 뒤 날짜는 화면에서 이어 센다."""
        ahead = [self.today + timedelta(days=i) for i in range(DAYS_AHEAD + 1)]
        for tid, items in self.fixed.items():
            t = self.towns[tid]
            for m in items:
                call, days = self.market_name(t, m), dates.upcoming(m["days"], self.today, sum(dates.opens(m["days"], d) and d.day != 31 for d in ahead) + 1)
                key = next((k for k, pair in dates.CYCLES.items() if set(m["days"]) <= set(pair)), steady_cycle(m["id"]))
                self.art.meet(f"meet-{m['id']}.png", call, dates.days_text(m["days"]), m["address"], key)
                self.write(f"meet/{m['id']}/", "meet.html", title=f"{call} 장날 {dates.days_text(m['days'])}, 둘이 가는 약속장 | 가는 날이 장날",
                           description=f"{call}은 {dates.days_text(m['days'])}마다 섭니다. 날과 시각을 정해 보내면, 받은 사람이 같은 장날을 달력에 넣거나 다음 장날을 제안할 수 있습니다. {m['address']}",
                           image=f"meet-{m['id']}.png", t=t, m=m, call=call, days=days, cycle=dates.cycle_of(days[0]),
                           line=self.about(m) if self.empty else self.tell.line(tid))

    def page_look(self) -> None:
        """일력 읽는 법. 색과 종이의 뜻, 휴대폰 첫 화면을 어떻게 놓았는지."""
        self.art.question("look.png", "일력 읽는 법: 벽 색, 잉크 색, 휴대폰 첫 화면", 5, "4-9", "벽 색", "가지")
        self.write("look/", "look.html", title="일력 읽는 법: 벽 색은 장날, 잉크 색은 요일 | 가는 날이 장날",
                   description="벽 색 다섯 가지와 잉크 색이 무엇을 뜻하는지, 가로 360px 휴대폰에서 날짜와 장 이름과 단추를 어떻게 놓았는지 화순 장으로 보입니다.",
                   image="look.png", phone=self.phone, wall=og.WALL, cycle="5-10")

    def page_unnamed(self) -> None:
        f = self.facts()
        n = len(self.zero) or len(self.quiet)
        self.art.unnamed("unnamed.png", n, f["total"], self.quiet_word_passive)
        self.write("unnamed/", "unnamed.html", title=f"AI {self.tell.ai}이 {self.quiet_word} 고을 {n}곳 ({self.g['week_start']} 주) | 가는 날이 장날",
                   description=f"갈 곳을 묻는 말 {self.g['pool']['read']}가지에 AI {self.tell.ai}이 답한 {say.comma(self.g['pool']['answers'])}건에서 시·군 이름을 세었습니다. {f['total']}곳 가운데 {n}곳은 {'이름이 한 번도 나오지 않았습니다' if self.zero else '거의 불리지 않았습니다'}.",
                   image="unnamed.png", facts=f, cycle="2-7")

    def page_method(self) -> None:
        verified = {"names": sum(len(t.marks) for t in self.towns.values())}
        self.art.question("method.png", "고을 이름을 이렇게 셌습니다", sum(1 for t in self.goeul if self.stat[t.id]["called"]), "3-8")
        self.write("method/", "method.html", title="세는 법과 한계 | 가는 날이 장날",
                   description="AI 답변에서 고을 이름을 세는 규칙, '0번'의 뜻과 한계, 쓴 데이터와 GenRank.com API 경로를 적었습니다.",
                   image="method.png", cycle="3-8", verified=verified)

    def page_404(self) -> None:
        self.write("404.html", "404.html", title="이미 뜯어낸 날이거나 없는 주소입니다 | 가는 날이 장날",
                   description="찾는 날짜나 고을이 없습니다. 오늘 장으로 가세요.", image="home.png", index=False, cycle="4-9")

    # ── 딸린 파일 ──

    def calendars(self) -> None:
        """시장마다 다달이 되풀이되는 달력 파일. 시작 날짜를 고정해 매주 같은 파일이 나오게 한다."""
        folder = self.out / "ics"
        folder.mkdir(exist_ok=True)
        stamp = self.m["as_of"].replace("-", "")
        for tid, items in self.fixed.items():
            for m in items:
                first = dates.upcoming(m["days"], date(2026, 12, 1), 1)[0]
                name = f"{self.market_name(self.towns[tid], m)} 장날"
                link = f"{self.base_url}town/{tid}/" if self.base_url else ""
                lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//ganeun-nari-jangnal//ko", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
                         f"X-WR-CALNAME:{name}", "BEGIN:VEVENT", f"UID:{m['id']}@ganeun-nari-jangnal", f"DTSTAMP:{stamp}T000000Z",
                         f"DTSTART;VALUE=DATE:{first:%Y%m%d}", f"DTEND;VALUE=DATE:{first + timedelta(days=1):%Y%m%d}",
                         f"RRULE:FREQ=MONTHLY;BYMONTHDAY={','.join(map(str, dates.month_days(m['days'])))}",
                         f"SUMMARY:{name}", f"LOCATION:{ics_text(m['address'])}",
                         f"DESCRIPTION:{ics_text('명절이나 궂은 날에는 쉬거나 날짜가 바뀔 수 있으니 가기 전에 확인하세요. 장날 출처: 공공데이터포털 ' + self.m['source'])}"]
                if link:
                    lines.append(f"URL:{link}")
                lines += ["END:VEVENT", "END:VCALENDAR", ""]
                (folder / f"{m['id']}.ics").write_bytes("\r\n".join(fold(x) for x in lines).encode("utf-8"))

    def robots(self) -> None:
        lines = ["User-agent: *", "Allow: /"]
        if self.base_url:
            lines.append(f"Sitemap: {self.base_url}sitemap.xml")
            urls = "\n".join(f"  <url><loc>{self.base_url}{quote(p)}</loc><lastmod>{self.today}</lastmod></url>" for p in sorted(self.pages, key=lambda p: p.count("/")))
            (self.out / "sitemap.xml").write_text(
                f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n', encoding="utf-8", newline="\n")
        (self.out / "robots.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def ics_text(s: str) -> str:
    return s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def fold(line: str) -> str:
    """달력 파일 규칙: 한 줄은 75바이트까지."""
    raw, out = line.encode("utf-8"), []
    while len(raw) > 73:
        cut = 73
        while raw[cut] & 0xC0 == 0x80:
            cut -= 1
        out.append(raw[:cut])
        raw = raw[cut:]
    out.append(raw)
    return "\r\n ".join(x.decode("utf-8") for x in out)
