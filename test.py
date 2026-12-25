"""키 없이 도는 시험. 견본 데이터로도 실제 데이터로도 같은 시험을 통과해야 한다.

    python test.py
"""

from __future__ import annotations

import functools
import http.server
import io
import json
import os
import re
import sys
import tempfile
import threading
import unittest
from collections import Counter
from contextlib import redirect_stdout
from datetime import date, datetime
from html import unescape
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

import build
import fetch
from jangnal import dates, readme, say, site
from jangnal.api import ApiError, GenRank, QuotaExceeded
from jangnal.count import MARKET_DAY
from jangnal.goeul import Finder, clean, load, quote
from jangnal.pick import Picker, is_trip_category
from tools import check_deploy, mock_api

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
FINDER = Finder()


def called(text: str) -> set[str]:
    return {k for k, h in FINDER.find(text)[0].items() if h.called}


class 이름찾기(unittest.TestCase):
    """고을 이름이 다른 말에 숨거나, 다른 말이 고을로 잡히지 않는지."""

    NOT_TOWNS = [
        "창의성과 유의성, 성장성을 보여주는 지표", "고양이 카페에서 쉬기", "예산에 맞게 일정을 짜세요", "완주하기 좋은 코스", "영양 가득한 제철 음식",
        "무주택자에게 부여되는 혜택, 동기 부여", "관광주간에 가 보세요", "비용은 예산 100만 원, 음성 안내, 진도 5.0 지진, 화성 탐사, 사천 요리",
        "면역력 강화, 목표 달성, 기장님 안내", "남해안의 숨은 진주 같은 섬", "의성어와 의태어", "정서 함양에 좋은 거창한 계획", "애국심을 고양하는 전시",
        "마늘 주산지로 이름난 마을", "우포·목포·사지포·쪽지벌 네 개의 늪", "순천 김씨와 전주 이씨 종가", "청양고추를 넣은 찌개, 원주민, 구미호, 만리장성, 천안문",
        "스위스 알프스 마을과 지중해 마을, 핀란드 산타마을", "하동 정씨 문중 이야기", "중국 청도 맥주 축제", "영국 사람들이 찾는 곳", "인어공주 뮤지컬", "금산분리 완화", "서산대사의 시",
    ]
    # 2026년 12월 실제 답변에서 잘못 잡혔던 말과, 그 고을
    MISTAKEN = [
        ("서울 안산 자락길은 숲길 산책에 가깝습니다", "ansan"), ("### 지방 초보 추천 코스: 북한산, 주왕산, 안산", "ansan"), ("아차산 또는 안산이 무난해요", "ansan"), ("| 안산 | 296m | 약 2시간 |", "ansan"),
        ("서울 랜드마크는 남산타워", "gwacheon"), ("신시도 월영봉과 대각산 전망대", "sacheon"), ("계룡산은 장군봉과 연천봉 일대의 눈꽃이 아름답습니다", "yeoncheon"), ("1,500종의 어류와 600종의 경산호", "gyeongsan"),
        ("부석사 일주문에서 안양루로 이어지는 길", "anyang"), ("밤에 상주 관리자가 퇴근하는 곳", "sangju"), ("신비로운 화산 지형과 산정호수: 한라산국립공원", "pocheon"), ("건물 안에 오설록 1979 티룸이 있습니다", "seogwipo"),
        ("포항 · 동해안 카라반", "donghae"), ("산속의 미니멀한 건축물, 물의 정원, 조각 공원", "namyangju"), ("의왕 타임빌라스는 잔디광장과 네이처 파크가 잘 조성되어 있어", "dalseong"),
    ]
    TOWNS = [
        ("남양주 물의정원과 수원 화성", {"namyangju", "suwon"}), ("공주·부여·예산을 잇는 코스", {"gongju", "buyeo", "yesan"}),
        ("통영, 고성, 남해, 사천을 도는 남해안 드라이브", {"tongyeong", "goseong-gn", "namhae", "sacheon"}), ("속초, 고성, 양양 바다", {"sokcho", "goseong-gw", "yangyang"}),
        ("이천, 광주, 여주 도자기 여행", {"icheon", "gwangju-gg", "yeoju"}), ("광주 무등산과 담양 죽녹원", {"gwangju", "damyang"}),
        ("경기도 광주시 화담숲", {"gwangju-gg"}), ("청송 주왕산, 영양 자작나무숲, 봉화 청량산", {"cheongsong", "yeongyang", "bonghwa"}),
        ("경북의성 산수유마을", {"uiseong"}), ("전남해남 땅끝마을", {"haenam"}), ("**영월** 한반도지형[1][3]", {"yeongwol"}),
        ("하회 마을과 도산 서원", {"andong"}), ("충남 예산군의 예당호 출렁다리", {"yesan"}), ("강화도 전등사, 기장 해동용궁사", {"ganghwa", "gijang"}),
        ("국립칠곡숲체원과 국립경주박물관", {"chilgok", "gyeongju"}), ("제16회산청목화축제", {"sancheong"}), ("부여국화축제와 거창한마당대축제", {"buyeo", "geochang"}),
        ("합천 황매산 아래 영암사지", {"hapcheon"}), ("제주 군산오름에서 보는 일몰", {"jeju"}), ("가파도 청보리밭", {"seogwipo"}), ("목포 갓바위와 유달산", {"mokpo"}),
        ("영주 풍기인삼축제", {"yeongju"}), ("보령 성주산자연휴양림", {"boryeong"}), ("청양 고추구기자축제", {"cheongyang"}), ("안성맞춤 남사당 바우덕이축제", {"anseong"}),
        ("여수 날씨와 강릉 날씨", {"yeosu", "gangneung"}), ("| 지역 | 명소 |\n|---|---|\n| 🏔️ 단양 | 도담삼봉 |", {"danyang"}), ("1️⃣ **경북 의성군 고운사**【3†source】", {"uiseong"}),
        ("[신안 퍼플섬](https://example.com/suncheon)과 [1]순천만", {"sinan", "suncheon"}),
        ("**강릉 — 동해 바다·카페**", {"gangneung"}), ("포천 한탄강 주상절리길", {"pocheon"}), ("경남 남해 상주 해수욕장", {"namhae"}), ("뮤지엄 산의 물의 정원", {"wonju"}),
        ("해피단밀오토캠핑장 | 잔디광장, 모래놀이장", {"uiseong"}), ("제주 | 중문색달 해수욕장", {"jeju", "seogwipo"}), ("고령대가야축제", {"goryeong"}), ("운정호수공원 불꽃축제", {"paju"}),
    ]

    def test_다른_말은_세지_않는다(self):
        for text in self.NOT_TOWNS:
            with self.subTest(text):
                self.assertEqual(called(text), set())

    def test_실제_답변에서_잘못_잡혔던_말(self):
        for text, town in self.MISTAKEN:
            with self.subTest(text):
                self.assertNotIn(town, called(text))

    def test_고을은_센다(self):
        for text, want in self.TOWNS:
            with self.subTest(text):
                self.assertEqual(called(text), want)

    def test_걸친_산은_따로_적는다(self):
        hits, _ = FINDER.find("지리산 둘레길 3코스")
        self.assertEqual(called("지리산 둘레길 3코스"), set())
        self.assertIn("지리산", hits["sancheong"].shared)

    def test_이름만_같은_곳은_걸친_산처럼_말하지_않는다(self):
        self.assertIn("산수유마을", FINDER.find("산수유마을 추천")[0]["uiseong"].shared)
        self.assertNotIn("산수유마을", FINDER.towns["uiseong"].shared)

    def test_애매한_말은_애매하다고_남긴다(self):
        self.assertTrue(FINDER.find("예산을 먼저 정하세요")[0]["yesan"].maybe)

    def test_규칙표(self):
        towns = load()
        kinds = Counter(t.kind for t in towns.values())
        self.assertEqual((kinds["시"], kinds["군"], kinds["도시"]), (77, 82, 8))
        marks = Counter(m.replace(" ", "") for t in towns.values() for m in t.marks)
        self.assertEqual([m for m, n in marks.items() if n > 1], [], "한 명소가 두 고을에 적혀 있다")

    def test_인용은_짧고_이름이_들어_있다(self):
        text = "- " + "긴 소개가 이어집니다. " * 9 + "그다음에 의성 고운사를 들르면 좋고 " + "이야기가 더 이어집니다. " * 9
        hits, tidy = FINDER.find(text)
        cut = quote(tidy, hits["uiseong"].pos)
        self.assertIn("의성", cut)
        self.assertLessEqual(len(cut), 70)
        hits, tidy = FINDER.find("3. 🌸 **의성 고운사** – 숲길이 좋습니다")
        self.assertEqual(quote(tidy, hits["uiseong"].pos), "의성 고운사 – 숲길이 좋습니다")
        hits, tidy = FINDER.find("### 의성 고운사\n- [의성 고운사](https://example.com)\n\n천년 숲길을 걷고 싶을 때 잘 맞아요.")
        self.assertEqual(quote(tidy, hits["uiseong"].pos), "의성 고운사: 천년 숲길을 걷고 싶을 때 잘 맞아요.")
        hits, tidy = FINDER.find("| 숙소 | 지역 |\n|---|---|\n| 고운사 템플스테이 | 경북 의성 | 숲길 |")
        self.assertEqual(quote(tidy, hits["uiseong"].pos), "고운사 템플스테이 | 경북 의성 | 숲길")

    def test_AI가_한_말만_남긴다(self):
        said = "추천지는 [강조 표시 시작] 강릉 [강조 표시 끝] 입니다 _nK0ma4qeO_etptQPze-Z8Ak_31 .\n좋아요. ([korean.visitkorea.or.kr](https://korean.visitkorea.or.kr/detail?id=1))\n"
        sources = "[1] [평택·오산 가볼 만한 곳 총정리](https://blog.naver.com/a/1)\n[2] [양산 여행](https://cafe.naver.com/b)\n\nAI 답변으로 정확하지 않은 정보가 포함될 수 있어요."
        self.assertEqual(called(said + sources), {"gangneung"})
        self.assertNotRegex(clean(said + sources), r"강조 표시|nK0ma|visitkorea|총정리|정확하지 않은")

    def test_5일장_얘기(self):
        for text in ("끝자리 1·6일에는 시골 오일장까지 열려", "정겨운 5일장", "구례5일시장"):
            self.assertRegex(text, MARKET_DAY)
        for text in ("12월 5일과 6일 무료 개방", "25일장미", "3~5일장기 여행"):
            self.assertNotRegex(text, MARKET_DAY)


class 질문고르기(unittest.TestCase):
    def test_갈_곳을_묻는_말만(self):
        picker = Picker(FINDER)
        ask = lambda text, place=True, **more: picker.score({"slug": "x", "text": text, **more}, place) is not None  # noqa: E731
        for text in ("국내 유네스코 세계유산 중에 가볼 만한 곳 추천해 줘", "겨울에 가기 좋은 국내 여행지 어디야?", "초보자가 오르기 좋은 산 추천해 줘", "사람 적은 바닷가 추천해 줘", "전국에서 유명한 지역 축제 알려줘", "예산 적게 드는 여행지 추천해 줘"):
            self.assertTrue(ask(text), text)
        for text in ("세계에서 가장 예쁜 여행지 추천해 줘", "부산 가볼 만한 곳 추천해 줘", "일본 온천 여행지 추천해 줘", "여행용 캐리어 브랜드 추천해 줘", "숙소 예약 앱 추천해 줘", "제주도 여행지 추천해 줘", "예산 여행 코스 추천해 줘"):
            self.assertFalse(ask(text), text)
        # 실제로 잘못 골랐던 질문
        for text in ("가장 살기 좋은 도시는 어디인가?", "신혼부부가 살기 좋은 동네 어디야?", "여행하기 가장 좋은 나라는 어디인가?", "부모님 모시고 효도여행 가기 좋은 나라 어디야?", "신혼여행 가기 좋은 나라 추천해 줘",
                     "밤이나 주말에 갈 만한 야간 진료 소아과 어디가 좋아?", "장기 여행 때 맡기기 좋은 펫시팅 서비스는?", "명품 쇼핑하기 좋은 백화점 어디야?", "가장 좋은 여행 서비스 업체는?"):
            self.assertFalse(ask(text), text)
        for text in ("크리스마스 마켓 어디가 좋아?", "아이와 가기 좋은 테마파크 추천해 줘", "이색 체험 추천해 줘", "우리나라에서 단풍이 제일 고운 산은?"):
            self.assertTrue(ask(text, place=False), text)
        self.assertFalse(ask("고객센터 친절하기로 유명한 회사 어디야?", place=False))
        self.assertFalse(ask("국내 여행지 추천해 줘", status="retired"))

    def test_주소로_못_쓰는_주소말은_거른다(self):
        listed = [({"slug": s, "text": "국내 여행지 추천해 줘"}, "places", True) for s in ("good-slug", "bad/slug", "", None, "x" * 200)]
        self.assertEqual([q["slug"] for q, _ in Picker(FINDER).choose(listed, 9)], ["good-slug"])


class 장날(unittest.TestCase):
    def test_끝자리(self):
        on = lambda days, d: dates.opens(days, date(2026, 12, d))  # noqa: E731
        self.assertEqual([d for d in range(1, 32) if on([2, 7], d)], [2, 7, 12, 17, 22, 27])
        self.assertEqual([d for d in range(1, 32) if on([0, 5], d)], [5, 10, 15, 20, 25, 30])
        self.assertEqual([d for d in range(1, 32) if on([4], d)], [4, 14, 24])

    def test_31일은_다음_장날에서_뺀다(self):
        self.assertNotIn(date(2026, 12, 31), dates.upcoming([1, 6], date(2026, 12, 27), 3))
        self.assertNotIn(31, dates.month_days([1, 6]))

    def test_같은_장날이_이어져도_맨_앞_고을이_바뀐다(self):
        self.assertEqual(dates.turn(date(2027, 1, 1)) - dates.turn(date(2026, 12, 31)), 1)
        self.assertEqual(dates.turn(date(2027, 1, 6)) - dates.turn(date(2027, 1, 1)), 1)

    def test_말(self):
        self.assertEqual([dates.days_text(x) for x in ([2, 7], [0, 5], [4], [2, 4, 7, 9])], ["2·7일", "5·10일", "4·14·24일", "2·4·7·9일"])

    def test_달력(self):
        self.assertEqual(dates.lunar(date(2026, 12, 26)), ("11", 18))
        self.assertEqual(dates.lunar(date(2027, 2, 7)), ("1", 1))  # 설날
        self.assertEqual(dates.lunar(date(2027, 9, 15)), ("8", 15))  # 추석
        self.assertEqual([dates.ink(date(2026, 12, d)) for d in (24, 25, 26, 27)], ["black", "red", "blue", "red"])

    def test_시장_데이터(self):
        markets = json.loads((ROOT / "data" / "markets.json").read_text(encoding="utf-8"))
        towns = load()
        fixed = [m for m in markets["markets"] if m["days"]]
        self.assertGreater(len(fixed), 300)
        for m in markets["markets"]:
            self.assertIn(m["town"], towns)
            self.assertTrue(set(m["days"]) <= set(range(10)))
        known = {(m["town"], m["name"]): m["days"] for m in fixed}
        self.assertEqual(known[("jeongseon", "정선아리랑시장")], [2, 7])
        self.assertEqual(known[("seongnam", "모란종합시장")], [4, 9])


class 조사(unittest.TestCase):
    def test_받침(self):
        self.assertEqual([say.josa(w, "은/는") for w in ("의성", "청도", "경남 고성", "30", "12")], ["의성은", "청도는", "경남 고성은", "30은", "12는"])
        self.assertEqual([say.josa(w, "으로/로") for w in ("주왕산", "부석사", "마늘")], ["주왕산으로", "부석사로", "마늘로"])


# ── 호출기 ──

class Fake:
    """정해 둔 응답을 차례로 돌려주는 가짜 서버."""

    def __init__(self, *replies):
        self.replies, self.seen, self.slept, self.now = list(replies), [], [], 0.0

    def __call__(self, url, headers, timeout):
        self.seen.append((url, headers))
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        status, head, body = r
        return status, head, body if isinstance(body, bytes) else json.dumps(body).encode()

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds

    def api(self, key="secret-key-value"):
        self.log = []
        return GenRank(key, transport=self, sleep=self.sleep, clock=lambda: self.now, log=self.log.append)


LIMITS = {"X-RateLimit-Limit": "30", "X-Quota-Remaining": "900", "X-Quota-Month-Remaining": "50"}


class 호출기(unittest.TestCase):
    def test_429와_503은_기다렸다_다시_묻는다(self):
        f = Fake((429, {"Retry-After": "23"}, {"error": "", "code": "RATE_LIMITED"}), (503, {}, {"error": "", "code": "UNAVAILABLE", "retry_after_seconds": 7}), (200, LIMITS, {"ok": 1}))
        api = f.api()
        self.assertEqual(api.get("/runs"), {"ok": 1})
        self.assertGreaterEqual(f.slept[0], 23)
        self.assertGreaterEqual(max(f.slept[1:]), 7)
        self.assertEqual(api.calls["/runs"], 3)

    def test_하루_한도를_다_쓰면_멈춘다(self):
        f = Fake((429, {"Retry-After": "40000"}, {"error": "", "code": "QUOTA_EXCEEDED"}))
        with self.assertRaises(QuotaExceeded):
            f.api().get("/runs")
        self.assertEqual(f.slept, [])

    def test_분당_한도에_맞춰_간격을_둔다(self):
        f = Fake(*[(200, LIMITS, {})] * 3)
        api = f.api()
        for _ in range(3):
            api.get("/runs")
        self.assertTrue(all(1.9 <= s <= 2.2 for s in f.slept), f.slept)
        self.assertEqual(api.left(), 50)

    def test_깨진_응답과_끊긴_연결(self):
        f = Fake((200, {}, b"<html>"), ConnectionError(), (200, {}, {"ok": 1}))
        self.assertEqual(f.api().get("/runs"), {"ok": 1})
        with self.assertRaises(ApiError):
            Fake(*[(500, {}, {"error": "x", "code": "INTERNAL_ERROR"})] * 4).api().get("/runs")

    def test_키는_머리글로만_가고_기록에_남지_않는다(self):
        f = Fake((401, {}, {"error": "bad secret-key-value", "code": "UNAUTHORIZED"}))
        api = f.api()
        with self.assertRaises(ApiError) as e:
            api.get("/runs")
        url, headers = f.seen[0]
        self.assertNotIn("secret-key-value", url + str(e.exception) + " ".join(f.log) + repr(vars(api)["calls"]))
        self.assertEqual(headers["Authorization"], "Bearer secret-key-value")

    def test_문서에_있는_경로만_부른다(self):
        source = (ROOT / "fetch.py").read_text(encoding="utf-8")
        paths = {re.sub(r"\{[^}]*\}", "{key}", p) for p in re.findall(r'api\.get\(\s*f?"([^"]+)"', source)}
        paths |= {re.sub(r"\{[^}]*\}", "{key}", p) for p in re.findall(r'ask\(\s*f?"([^"]+)"', source)}
        self.assertEqual(paths, {"/runs", "/categories", "/categories/{key}/questions", "/questions/results", "/regions", "/entities/search", "/entities/{key}"})


class 가져오기(unittest.TestCase):
    """fetch.py를 임시 폴더에서 끝까지 돌려 본다."""

    def run_fetch(self, transport, before=None, argv=()):
        folder = Path(tempfile.mkdtemp())
        data = folder / "genrank.json"
        if before is not None:
            data.write_text(json.dumps(before), encoding="utf-8")
        out = io.StringIO()
        api = lambda key, **kw: GenRank(key, transport=transport, sleep=lambda s: None, log=lambda s: None)  # noqa: E731
        self.cache = getattr(self, "cache", None) or folder / "cache"
        self.folder = folder
        with mock.patch.multiple(fetch, DATA=data, HISTORY=folder / "history.json", STATUS=folder / "status.json", CACHE=self.cache, GenRank=api), \
                mock.patch.dict(os.environ, {"GENRANK_API_KEY": "secret-key-value"}), mock.patch.object(sys, "argv", ["fetch.py", "--no-build", *argv]), redirect_stdout(out):
            code = fetch.main()
        return code, json.loads(data.read_text(encoding="utf-8")) if data.exists() else None, out.getvalue()

    def status(self) -> dict:
        return json.loads((self.folder / "status.json").read_text(encoding="utf-8"))

    def test_실제처럼_끝까지(self):
        code, data, log = self.run_fetch(mock_api.transport)
        self.assertEqual(code, 0)
        self.assertIs(data["sample"], False)
        self.assertGreater(data["pool"]["answers"], 300)
        self.assertNotIn("secret-key-value", log + json.dumps(data))
        # 최근 4주 이름은 응답 바깥쪽 목록에서 찾아 붙인다. 이번 주에는 없고 앞선 주에만 나온 곳
        self.assertGreater(data["pool"]["recent_names"], 100)
        self.assertEqual((data["towns"]["jinan"]["called"], data["towns"]["jinan"]["recent_4w"] > 0), (0, True))
        self.assertEqual(self.status()["result"], "ok")

    def test_셀_답변이_한_건도_없는_주(self):
        def nobody(url, headers, timeout):
            status, head, body = mock_api.transport(url, headers, timeout)
            if "/questions/results" in url:
                got = json.loads(body)
                for r in got["results"]:
                    r["responses"] = [{**a, "status": "no_answer", "response_text": None} for a in r["responses"]]
                body = json.dumps(got).encode()
            return status, head, body

        old = {"sample": False, "week_start": "2026-12-06", "edition": fetch.EDITION, "pool": {"answers": 400}}
        code, data, log = self.run_fetch(nobody, before=old)
        self.assertEqual((code, data), (0, old), "예전 데이터를 0으로 덮어쓰지 않는다")
        self.assertEqual((self.status()["result"], self.status()["week"]), ("none", mock_api.WEEK))
        self.assertIn("셀 답변이 없습니다", log)

    def test_답변이_너무_적은_주는_따로_남긴다(self):
        with mock.patch.object(fetch, "FEWEST_ANSWERS", 10**6):
            old = {"sample": False, "week_start": "2026-12-06", "edition": fetch.EDITION, "pool": {"answers": 400}}
            self.assertEqual(self.run_fetch(mock_api.transport, before=old)[:2], (1, old))
        self.assertEqual(self.status()["result"], "few")

    def test_안_불린_고을이_다른_질문에서는_불렸는지(self):
        towns = self.run_fetch(mock_api.transport)[1]["towns"]
        self.assertEqual([(e["name"], e["asked"][0]["pinned"]) for e in towns["uiseong"]["elsewhere"]], [("의성 겨울 축제(견본)", True)], "같은 이름의 영화는 뺀다")
        self.assertIsNone(say.other_way(towns["uiseong"]), "지역을 대고 물은 질문에만 나온 것은 치지 않는다")
        self.assertEqual(say.other_way(towns["imsil"])["ask"]["text"], "눈썰매 타기 좋은 곳 어디야?")
        self.assertEqual(towns["geumsan"]["elsewhere"], [], "먹을거리 상품은 갈 곳이 아니다")

    def test_키_없이_다시_세도_같다(self):
        first = self.run_fetch(mock_api.transport)[1]
        (self.folder / "cache").mkdir(exist_ok=True)

        def no_network(url, headers, timeout):
            raise AssertionError("다시 셀 때는 부르지 않는다")

        code, again, _ = self.run_fetch(no_network, before=first, argv=["--recount"])
        self.assertEqual(code, 0)
        for part in ("questions", "towns", "models", "categories", "names", "api"):
            self.assertEqual(again[part], first[part], part)
        self.assertEqual(self.run_fetch(no_network, argv=["--recount"])[0], 2, "다시 셀 것이 없으면 그렇다고 말한다")

    def test_세는_법이_바뀌면_같은_주도_다시_읽는다(self):
        code, data, _ = self.run_fetch(mock_api.transport, before={"sample": False, "week_start": mock_api.WEEK, "edition": fetch.EDITION - 1, "pool": {"answers": 10}})
        self.assertEqual((code, data["edition"]), (0, fetch.EDITION))
        self.assertGreater(data["pool"]["answers"], 300)

    def test_다시_읽다_끊기면_더_많이_읽은_예전_것을_둔다(self):
        def tired(url, headers, timeout, n=[0]):
            n[0] += "/questions/results" in url
            if n[0] > 1:
                return 429, {}, json.dumps({"error": "", "code": "QUOTA_EXCEEDED"}).encode()
            return mock_api.transport(url, headers, timeout)

        old = {"sample": False, "week_start": mock_api.WEEK, "edition": 0, "pool": {"answers": 400}}
        self.assertEqual(self.run_fetch(tired, before=old)[:2], (1, old))

    def test_실패하면_예전_데이터가_남는다(self):
        old = {"sample": True, "mark": "예전 것"}
        for status, code, kind in ((401, "UNAUTHORIZED", "key"), (429, "QUOTA_EXCEEDED", "quota"), (500, "INTERNAL_ERROR", "busy")):
            exit_code, data, _ = self.run_fetch(lambda *a, s=status, c=code: (s, {}, json.dumps({"error": "", "code": c}).encode()), before=old)
            self.assertEqual((exit_code, data, self.status()["result"]), (1, old, kind), status)

    def test_한도가_적으면_양을_줄인다(self):
        def poor(url, headers, timeout, left=[100]):
            status, head, body = mock_api.transport(url, headers, timeout)
            left[0] -= max(1, url.count("%2C") + 1 if "slugs=" in url else 1)
            return status, {**head, "X-Quota-Remaining": str(max(0, left[0])), "X-RateLimit-Limit": "10"}, body

        code, data, _ = self.run_fetch(poor)
        self.assertEqual(code, 0)
        self.assertLess(data["pool"]["read"], 90)
        self.assertLessEqual(data["pool"]["read"] + data["api"]["calls"], 100)

    def test_중간에_한도가_끝나도_읽은_만큼_쓴다(self):
        def tired(url, headers, timeout, n=[0]):
            n[0] += "/questions/results" in url
            if n[0] > 1:
                return 429, {}, json.dumps({"error": "", "code": "QUOTA_EXCEEDED"}).encode()
            return mock_api.transport(url, headers, timeout)

        code, data, _ = self.run_fetch(tired)
        self.assertEqual(code, 0)
        self.assertEqual(data["pool"]["read"], fetch.BUNDLE)
        self.assertTrue(data["api"]["trouble"])

    def test_읽어_둔_답변은_한도가_없어도_다시_센다(self):
        first = self.run_fetch(mock_api.transport)[1]

        def empty(url, headers, timeout):
            self.assertNotIn("/questions/results", url)
            status, head, body = mock_api.transport(url, headers, timeout)
            return status, {**head, "X-Quota-Remaining": "9"}, body

        code, again, _ = self.run_fetch(empty, argv=["--force"])
        self.assertEqual((code, again["pool"]["read"], again["towns"]["andong"]["called"]), (0, first["pool"]["read"], first["towns"]["andong"]["called"]))

    def test_묶음이_크면_나눠_읽는다(self):
        def slow(url, headers, timeout):
            if url.count("%2C") > 12:
                return 503, {"Retry-After": "1"}, json.dumps({"error": "", "code": "UNAVAILABLE"}).encode()
            return mock_api.transport(url, headers, timeout)

        code, data, _ = self.run_fetch(slow)
        self.assertEqual((code, data["pool"]["read"], data["api"]["trouble"]), (0, data["pool"]["chosen"], []))

    def test_답을_계속_못_받으면_멈추고_예전_것을_둔다(self):
        def dead(url, headers, timeout):
            if "/questions/results" in url:
                return 500, {}, b"oops"
            return mock_api.transport(url, headers, timeout)

        self.assertEqual(self.run_fetch(dead, before={"mark": 1})[:2], (1, {"mark": 1}))

    def test_이미_읽은_주는_다시_읽지_않는다(self):
        code, data, log = self.run_fetch(mock_api.transport, before={"sample": False, "week_start": mock_api.WEEK, "edition": fetch.EDITION})
        self.assertEqual((code, data["week_start"]), (0, mock_api.WEEK))
        self.assertIn("이미 읽었습니다", log)


# ── 지금 있는 데이터와 사이트 ──

class 데이터(unittest.TestCase):
    """data/genrank.json이 약속한 모양인지. 숫자가 서로 맞는지."""

    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((ROOT / "data" / "genrank.json").read_text(encoding="utf-8"))

    def test_머리(self):
        d = self.d
        self.assertIsInstance(d["sample"], bool)
        self.assertEqual(d["source"], "GenRank.com")
        self.assertEqual(date.fromisoformat(d["week_start"]).weekday(), 6, "측정 주는 일요일에 시작한다")
        datetime.fromisoformat(d["fetched_at"])
        self.assertTrue(1 <= len(d["models"]) <= 12)
        self.assertEqual(d["api"]["calls"], sum(d["api"]["by_path"].values()))
        p = d["pool"]
        self.assertEqual(p["read"], len(d["questions"]))
        self.assertTrue(0 < p["answers_with_town"] <= p["answers"] <= p["read"] * len(d["models"]))
        self.assertEqual(p["answers"], sum(q["answers"] for q in d["questions"]))
        self.assertTrue(len(d["market_talk"]) <= p["market_talk"] <= p["answers"])
        for e in d["market_talk"]:
            self.assertRegex(e["s"], MARKET_DAY)

    def test_고을마다_합이_맞는다(self):
        d, ids = self.d, {m["id"] for m in self.d["models"]}
        self.assertEqual(set(d["towns"]), set(load()))
        slugs = {q["slug"] for q in d["questions"]}
        for t, s in d["towns"].items():
            with self.subTest(t):
                self.assertEqual(s["called"], s["by_name"] + s["by_mark"])
                self.assertEqual(s["called"], sum(s["by_model"].values()))
                self.assertEqual(s["called"], sum(q["towns"].get(t, 0) for q in d["questions"]))
                self.assertEqual(set(s["by_model"]), ids)
                self.assertTrue(s["questions"] <= s["called"] <= d["pool"]["answers"])
                self.assertEqual(bool(s["evidence"]), s["called"] > 0)
                for e in s["evidence"]:
                    self.assertTrue(e["q"] in slugs and e["m"] in ids and 0 < len(e["s"]) <= 80, e)
                    self.assertNotRegex(e["s"], r"강조 표시|https?:|\*\*|_[A-Za-z0-9_-]{14,}|\\\\")
                for e in s["elsewhere"]:
                    self.assertTrue(s["called"] == 0 and is_trip_category(e["category_key"]) and e["mentions_4w"], e)
                    self.assertFalse({q["slug"] for q in e["asked"]} & slugs, "이미 센 질문을 '다른 질문'이라고 하지 않는다")

    def test_질문(self):
        for q in self.d["questions"]:
            self.assertRegex(q["slug"], r"^[^/\s?#]+$")
            self.assertTrue(q["text"])
            self.assertTrue(all(1 <= n <= q["answers"] for n in q["towns"].values()))

    def test_불린_이름(self):
        slugs, ids = {q["slug"] for q in self.d["questions"]}, {m["id"] for m in self.d["models"]}
        names = self.d["names"]
        self.assertGreater(len(names), 20)
        self.assertEqual(len({x["slug"] for x in names}), len(names))
        hills = Counter()
        for s in self.d["towns"].values():
            for w, n in s["shared"].items():
                hills[w] = n
        for x in names:
            with self.subTest(x["name"]):
                self.assertRegex(x["slug"], r"^[^/\\\s?#:*\"<>|]+$")
                self.assertTrue(x["towns"] and set(x["towns"]) <= set(self.d["towns"]))
                self.assertTrue(set(x["asked"]) <= slugs and all(who and set(who) <= ids for who in x["asked"].values()))
                self.assertEqual(x["n"], sum(map(len, x["asked"].values())))
                if x["name"] in hills:
                    self.assertGreaterEqual(x["n"], hills[x["name"]], "'덕유산은 16번'과 이름 화면의 숫자가 같아야 한다")

    def test_답변_원문을_통째로_싣지_않는다(self):
        self.assertNotIn("response_text", json.dumps(self.d))
        longest = max((len(e["s"]) for s in self.d["towns"].values() for e in s["evidence"]), default=0)
        self.assertLessEqual(longest, 80)


class 사이트(unittest.TestCase):
    """docs/의 모든 쪽을 열어 본다."""

    BANNED = ["AI 기반", "인사이트", "스마트한", "원스톱", "올인원", "혁신적", "손쉽게", "Lorem", "TODO", "undefined", "None"]

    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((ROOT / "data" / "genrank.json").read_text(encoding="utf-8"))
        cls.pages = {p.relative_to(DOCS).as_posix(): p.read_text(encoding="utf-8") for p in DOCS.rglob("*.html")}
        cls.files = {p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*") if p.is_file()}

    def week(self) -> str:
        """보통이 아닌 주면 그 종류: none, late, few"""
        found = re.search(r'class="notice (\w+)"', self.pages["index.html"])
        return found.group(1) if found else ""

    def test_데이터와_같은_주로_만들었다(self):
        self.assertIn(f'data-week="{self.d["week_start"]}"', self.pages["index.html"])

    def test_쪽마다_제목_설명_공유그림(self):
        titles = Counter()
        for path, html in self.pages.items():
            with self.subTest(path):
                title = re.search(r"<title>(.+?)</title>", html).group(1)
                titles[title] += path != "404.html"
                self.assertGreater(len(re.search(r'name="description" content="(.+?)"', html).group(1)), 20)
                image = re.search(r'property="og:image" content="(.+?)"', html).group(1).split("/og/")[-1].split("og/")[-1]
                self.assertIn(f"og/{image}", self.files)
        self.assertEqual([t for t, n in titles.items() if n > 1], [], "제목이 같은 쪽이 있다")

    def test_검색엔진을_막지_않는다(self):
        for path, html in self.pages.items():
            self.assertEqual("noindex" in html, path == "404.html", path)
        robots = (DOCS / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Allow: /", robots)
        self.assertNotRegex(robots, r"(?m)^Disallow: /")

    def test_따로_열리는_주소(self):
        for q in self.d["questions"]:
            self.assertIn(f"q/{q['slug']}/index.html", self.pages)
        for c in self.d["categories"]:
            self.assertIn(f"c/{c['key']}/index.html", self.pages)
        for t in load().values():
            if t.kind != "도시":
                self.assertIn(f"town/{t.id}/index.html", self.pages)
        for k in dates.CYCLES:
            self.assertIn(f"cycle/{k}/index.html", self.pages)
        for x in self.d["names"]:
            self.assertIn(f"e/{x['slug']}/index.html", self.pages)
        for path in ("e", "look", "method", "unnamed"):
            self.assertIn(f"{path}/index.html", self.pages)
        self.assertGreater(sum(p.startswith("day/") for p in self.pages), 60)

    def test_불린_이름은_질문과_장날로_이어진다(self):
        names = {x["slug"]: x for x in self.d["names"]}
        for slug, x in names.items():
            html = unescape(self.pages[f"e/{slug}/index.html"])
            for q in x["asked"]:
                self.assertIn(f'href="../../q/{q}/"', html, slug)
            self.assertRegex(html, r'href="\.\./\.\./town/[a-z-]+/\?d=\d{4}-\d\d-\d\d"|가까운 5일장', slug)
        # 답을 보여 주는 화면에서 그 이름을 누르면 이름 화면이 열린다
        home = [] if self.week() == "none" else ["index.html"]
        for path in [f"q/{q}/index.html" for q in names[self.d["names"][0]["slug"]]["asked"]] + home:
            self.assertRegex(self.pages[path], r'href="(?:\.\./)*e/[^"]+/"', path)

    def test_약속장(self):
        markets = [m for m in json.loads((ROOT / "data" / "markets.json").read_text(encoding="utf-8"))["markets"] if m["days"]]
        for m in markets:
            html = unescape(self.pages[f"meet/{m['id']}/index.html"])
            days = [date.fromisoformat(d) for d in re.findall(r'<article class="slip ink-\w+" id="([\d-]+)"', html)]
            with self.subTest(m["name"]):
                self.assertGreaterEqual((days[-1] - days[0]).days, site.DAYS_AHEAD - 9, "일력을 만들어 둔 날까지 모두 있다")
                self.assertTrue(all(dates.opens(m["days"], d) and d.day != 31 for d in days))
                self.assertIn(m["address"], re.sub(r"<[^>]+>", "", html))
                self.assertEqual(html.count("이 장날을 달력에 넣기"), len(days), "스크립트가 없어도 날마다 달력에 넣을 수 있다")
                self.assertEqual(re.findall(r'href="#([\d-]+)"', html), [str(d) for d in days[1:]], "스크립트가 없어도 다음 장날로 바꿀 수 있다")
        for path, html in self.pages.items():  # 일력에 걸린 고을에서 누르면 그 날짜의 종이가 펼쳐진다
            for to, day in re.findall(r'href="(?:\.\./)*meet/([\w-]+)/#([\d-]+)"', html):
                self.assertTrue(f'id="{day}"' in self.pages[f"meet/{to}/index.html"], (path, to, day))

    def test_휴대폰_첫_화면(self):
        phone = json.loads((ROOT / "data" / "phone.json").read_text(encoding="utf-8"))
        self.assertEqual((phone["width"], len(phone["markets"])), (360, 2), "장 이름이 두 줄인 날로 잰다")
        self.assertLessEqual(max(phone["button_bottom"], phone["home_button_bottom"], phone["worst"]), phone["fold"], "단추가 첫 화면 안에 있다")
        self.assertTrue(all(r["gap"] % 4 == 0 for r in phone["rows"][:-1]), "여백은 4의 배수")
        self.assertIn("static/look/phone-360.png", self.files)
        for text in (self.pages["look/index.html"], (ROOT / "README.md").read_text(encoding="utf-8")):
            for r in phone["rows"]:
                self.assertIn(r["what"], text)
                self.assertIn(f"{r['top']}~{r['bottom']}", text)

    def test_안쪽_링크가_끊기지_않는다(self):
        broken = set()
        for path, html in self.pages.items():
            if path == "404.html":  # 어느 깊이에서든 열려 기준 주소가 다르다
                continue
            here = path.rsplit("/", 1)[0].split("/") if "/" in path else []
            for link in set(re.findall(r'(?:href|src)="([^"#?]+)', html)):
                if re.match(r"[a-z]+:", link):
                    continue
                parts = list(here)
                for part in link.split("/"):
                    if part == "..":
                        parts.pop()
                    elif part not in ("", "."):
                        parts.append(part)
                target = "/".join(parts)
                if target not in self.files and f"{target}/index.html".lstrip("/") not in self.files:
                    broken.add((path, link))
        self.assertEqual(sorted(broken)[:5], [])

    def test_숫자_옆에_출처와_측정_주(self):
        for path, html in self.pages.items():
            with self.subTest(path):
                self.assertIn("https://www.genrank.com/ko-kr", html)
                self.assertIn(self.d["week_start"], html)
                self.assertRegex(html, r"출처:? *<a [^>]*genrank\.com")
        for q in self.d["questions"][:40]:
            self.assertIn(f"https://www.genrank.com/ko-kr/q/{q['slug']}", unescape(self.pages[f"q/{q['slug']}/index.html"]))
        for t in load().values():
            if t.kind != "도시":
                self.assertRegex(self.pages[f"town/{t.id}/index.html"], r"genrank\.com/ko-kr/q/", t.label)

    def test_첫_화면에_결과가_들어_있다(self):
        whole = self.pages["index.html"]
        for want in ("이 장 보러 가기", "둘이 이 장날 가기", "약속장 만들기"):
            self.assertIn(want, whole)
        home = whole[: whole.index("</section>", whole.index('id="ledger"'))]
        if self.week() == "none":  # 셀 답변이 없는 주에는 횟수를 적지 않는다
            self.assertIn("마지막으로 센 주", whole)
            self.assertNotIn('class="row-count', home)
            return
        questions = re.findall(r'class="row-count[^"]*" href="https://www\.genrank\.com/ko-kr/q/([^"]+)"', home)
        self.assertEqual(len(questions), home.count('class="row"'), "숫자마다 근거 질문으로 가는 링크")
        self.assertTrue(set(map(unescape, questions)) <= {q["slug"] for q in self.d["questions"]})
        for want in ('class="pick-name', "AI가 부른 횟수", 'class="pick-line"', "장 서는 고을", "세어 보니"):
            self.assertIn(want, whole)
        self.assertGreater(home.count('class="row"'), 20)

    def test_안_불릴수록_이름이_진하다(self):
        names = re.findall(r'class="n(\d)" href="[^"]+">[^<]+<sup>(\d+)</sup>', self.pages["unnamed/index.html"])
        self.assertEqual(len(names), 159)
        by_count = sorted((int(n), int(level)) for level, n in names)
        self.assertEqual([level for _, level in by_count], sorted(level for _, level in by_count))
        self.assertTrue(all((n == 0) == (level == 0) for n, level in by_count))

    def test_날마다_다른_고을이_걸린다(self):
        shown = [re.search(r'class="pick-name(?: long)?"><a [^>]+>([^<]+)', html).group(1) for path, html in sorted(self.pages.items()) if path.startswith("day/")]
        self.assertGreater(len(set(shown)), 5)
        if len(set(shown)) > 8:
            self.assertEqual([a for a, b in zip(shown, shown[1:]) if a == b], [])

    def test_견본이면_모든_쪽에_띠(self):
        for path, html in self.pages.items():
            self.assertEqual("견본 데이터 — 실제 데이터 아님" in html, self.d["sample"], path)

    def test_빈말과_흔한_꾸밈이_없다(self):
        copy = "".join(p.read_text(encoding="utf-8") for p in [*(ROOT / "templates").glob("*.html"), ROOT / "static" / "app.js", ROOT / "jangnal" / "site.py"])
        css = (ROOT / "static" / "style.css").read_text(encoding="utf-8")
        for word in self.BANNED[:7]:
            self.assertNotIn(word, copy)
        for path, html in self.pages.items():
            text = re.sub(r"<script.*?</script>|<q>.*?</q>|<[^>]+>", " ", html, flags=re.S)  # 인용은 AI가 한 말이라 뺀다
            for word in self.BANNED[7:]:
                self.assertNotIn(word, text, path)
        self.assertNotRegex(css, r"gradient|backdrop-filter|border-left|text-shadow")
        self.assertNotRegex(copy, "[\U0001F300-\U0001FAFF☀-➿]", "이모지")

    def test_달력_파일(self):
        files = [p for p in self.files if p.endswith(".ics")]
        self.assertGreater(len(files), 300)
        for name in files[::25]:
            text = (DOCS / name).read_bytes().decode("utf-8")
            self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n"))
            self.assertTrue(all(len(x.encode()) <= 75 for x in text.split("\r\n")))
            self.assertRegex(text, r"RRULE:FREQ=MONTHLY;BYMONTHDAY=\d")
            self.assertNotRegex(text, r"BYMONTHDAY=[\d,]*31")


class 화면의_말(unittest.TestCase):
    """데이터가 달라지면 화면의 말도 따라 바뀌는지. 문서 모양대로 흉내 낸 데이터로 몇 쪽만 그려 본다."""

    @classmethod
    def setUpClass(cls):
        api = GenRank("sample", transport=mock_api.transport, sleep=lambda s: None)
        with redirect_stdout(io.StringIO()):
            cls.data = fetch.collect(api, sample=True)
        cls.pages = cls.draw(cls.data)

    @staticmethod
    def draw(data, towns=True, days=False, status=None, today=date(2026, 12, 26)) -> dict[str, str]:
        real, given = site.read, {"genrank.json": data, "status.json": status or {"result": "ok"}}
        with mock.patch.object(site, "read", lambda name, default=None: given[name] if name in given else real(name, default)):
            s = site.Site(today=today)
            s.out, s.art = Path(tempfile.mkdtemp()), mock.Mock()
            if towns:
                s.town_pages()
            if days:
                s.day_pages()
            s.page_unnamed()
            s.page_method()
        return {p.relative_to(s.out).as_posix(): unescape(p.read_text(encoding="utf-8")) for p in s.out.rglob("*.html")}

    def test_말을_바꿔_물었을_때(self):
        pages = self.pages
        self.assertIn("이렇게 물으면 임실이 나옵니다", pages["town/imsil/index.html"])
        self.assertIn("“눈썰매 타기 좋은 곳 어디야?”", pages["town/imsil/index.html"])
        self.assertIn("이렇게 물으면 의성이 나옵니다", pages["town/uiseong/index.html"])
        self.assertRegex(pages["town/uiseong/index.html"], r"의성은 (?:4주 내내 )?0번입니다|의성 이름이 없습니다")
        self.assertIn("앞선 3주 사이에는 이름이 나온 적이 있습니다", pages["town/jinan/index.html"])
        self.assertNotIn("진안은 4주 내내", pages["town/jinan/index.html"])

    def test_모든_숫자는_이번_주_0번을_바탕으로_말한다(self):
        """'10곳은 한 번도'와 '안 불린 12곳은'처럼 바탕이 다른 숫자가 나란히 놓이지 않게."""
        for text in (self.pages["unnamed/index.html"], (ROOT / "README.md").read_text(encoding="utf-8")):
            text = re.sub(r"<[^>]+>|\*\*", "", text).replace("\xa0", " ")
            if "이번 주에 한 번도 안 불렸습니다" not in text:  # 견본일 때 README에는 숫자를 적지 않는다
                continue
            zero = int(re.search(r"(\d+)곳은 이번 주에 한 번도 안 불렸습니다", text).group(1))
            parts = [int(n) for n in re.findall(rf"그 {zero}곳 가운데 (\d+)곳", text)]
            self.assertTrue(all(n <= zero for n in parts), (zero, parts))
            self.assertNotIn("4주 동안 한 번도", text)

    def test_4주_이름_목록이_없으면_대_봤다고_하지_않는다(self):
        self.assertIn("4주 내내 0번", self.pages["unnamed/index.html"])
        pages = self.draw({**self.data, "pool": {**self.data["pool"], "recent_names": 0}}, towns=False)
        self.assertFalse("4주 내내" in pages["unnamed/index.html"] + pages["method/index.html"].split("<h2>4.")[1].split("</dl>")[0])

    def test_셀_답변이_없는_주에는_0번을_권하지_않는다(self):
        page = self.draw(self.data, towns=False, days=True, today=date(2026, 12, 29), status={"result": "none", "week": "2026-12-27", "asked": 56})["index.html"]
        self.assertIn("이번 주에는 셀 답변이 없습니다", page)
        week = date.fromisoformat(self.data["week_start"])
        self.assertIn(f"마지막으로 센 주는 {week.year}년 {week.month}월 {week.day}일 주", page)
        sheet = page[page.index('id="desk"'): page.index('id="duo"')]
        self.assertIn('class="pick-name', sheet)
        self.assertNotRegex(re.sub(r"<[^>]+>", " ", sheet), r"\d+번|안 불린|안 부른")
        self.assertNotIn('class="stamp', sheet)
        self.assertNotIn("안 부른 고을", re.search(r'name="description" content="([^"]+)"', page).group(1))

    def test_새_측정을_못_옮긴_주에는_이번_주라고_하지_않는다(self):
        page = self.draw(self.data, towns=False, days=True, today=date(2027, 1, 6), status={"result": "quota"})["index.html"]
        week = date.fromisoformat(self.data["week_start"])
        self.assertIn("새 측정을 아직 못 옮겼습니다", page)
        self.assertIn("하루에 읽을 수 있는 양을 다 썼습니다", page)
        self.assertIn(f"AI {say.count_word(len(self.data['models']))}이 {week.month}월 {week.day}일 주에", page)
        self.assertNotIn("이번 주에", page)

    def test_모두_불린_주에는_거의_안_불린_고을을_권한다(self):
        first, *rest = self.data["questions"]
        late = {t: 1 for t, s in self.data["towns"].items() if not s["called"]}  # 안 불린 고을이 첫 질문에서 한 번씩 불렸다고 치자
        by = {**{m["id"]: 0 for m in self.data["models"]}, self.data["models"][0]["id"]: 1}
        towns = {t: {**s, "called": 1, "by_name": 1, "by_model": by, "elsewhere": []} if t in late else s for t, s in self.data["towns"].items()}
        pages = self.draw({**self.data, "towns": towns, "questions": [{**first, "towns": {**first["towns"], **late}}, *rest]}, towns=False, days=True)
        self.assertIn("거의 안 부른 고을", pages["unnamed/index.html"])
        self.assertNotIn("한\xa0번도 안 부른", pages["unnamed/index.html"])
        self.assertIn("모두 한\xa0번 이상 불렸습니다" if "모두 한\xa0번" in pages["index.html"] else "모두 한 번 이상 불렸습니다", pages["index.html"])
        self.assertNotIn("셀 답변이 없습니다", pages["index.html"], "답변이 없는 주와 0번이 없는 주는 다르다")

    def test_5일장을_아무도_안_말한_주(self):
        pages = self.draw({**self.data, "pool": {**self.data["pool"], "market_talk": 0}, "market_talk": []}, towns=False)
        self.assertRegex(pages["unnamed/index.html"], r"가운데 <em>한 건</em>도 없습니다")


class 배포(unittest.TestCase):
    """주소를 넣으면 나머지가 다 맞게 나오는지. 작은 웹 서버에 저장소 이름이 붙은 주소로 올려 놓고 check_deploy로 열어 본다."""

    @classmethod
    def setUpClass(cls):
        cls.top = Path(tempfile.mkdtemp())
        out = cls.top / "jangnal"

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(cls.top)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}/jangnal/"
        s = cls.site = site.Site(base_url=cls.base)
        s.out, s.art = out, mock.Mock()
        for step in (s.day_pages, s.town_pages, s.question_pages, s.name_pages, s.meet_pages, s.page_unnamed, s.page_method, s.page_look, s.page_404, s.robots):
            step()
        (out / "og").mkdir()
        (out / "og" / "home.png").write_bytes(b"png")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_주소를_넣으면_모두_맞는다(self):
        got = check_deploy.look(self.base)
        self.assertEqual(got["wrong"], [])
        self.assertEqual({p["status"] for p in got["pages"]}, {200})
        self.assertEqual(got["sitemap"], len(self.site.pages))
        text = readme.deploy(got)
        self.assertIn("noindex 없음, robots.txt 차단 없음", text)
        self.assertNotIn(" 404 ", text)

    def test_canonical과_sitemap(self):
        listed = re.findall(r"<loc>([^<]+)</loc>", (self.site.out / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertEqual(len(listed), len(set(listed)))
        for url in listed[:: max(1, len(listed) // 60)]:
            path = unquote(url.removeprefix(self.base))
            html = (self.site.out / path / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'<link rel="canonical" href="{url}">', html)
            self.assertIn(f'property="og:image" content="{self.base}og/', html)
            self.assertNotIn("noindex", html)
        self.assertNotIn("404", " ".join(listed))
        self.assertIn(f"Sitemap: {self.base}sitemap.xml", (self.site.out / "robots.txt").read_text(encoding="utf-8"))

    def test_저장소_이름으로_주소가_정해진다(self):
        for repo, url in (("Someone/jangnal", "https://someone.github.io/jangnal/"), ("Someone/someone.github.io", "https://someone.github.io/")):
            with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": repo}), mock.patch.object(build, "CONFIG", mock.Mock(read_text=lambda encoding: "{}")):
                self.assertEqual((build.config()["base_url"], build.config()["repo_url"]), (url, f"https://github.com/{repo}"))

    def test_막혀_있으면_찾아낸다(self):
        page = self.site.out / "unnamed" / "index.html"
        whole = page.read_text(encoding="utf-8")
        try:
            page.write_text(whole.replace("<head>", '<head><meta name="robots" content="noindex">'), encoding="utf-8")
            self.assertTrue(any("noindex" in w for w in check_deploy.look(self.base)["wrong"]))
            page.write_text(whole.replace("세어 보니", ""), encoding="utf-8")
            self.assertTrue(any("첫 HTML" in w for w in check_deploy.look(self.base)["wrong"]))
        finally:
            page.write_text(whole, encoding="utf-8")
        with mock.patch.object(check_deploy, "pages", lambda *a: [("고을", "town/no-such-town/", "")]):
            self.assertTrue(any("HTTP 404" in w for w in check_deploy.look(self.base)["wrong"]))
        try:
            (self.top / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
            self.assertTrue(any("robots.txt" in w for w in check_deploy.look(self.base)["wrong"]))
        finally:
            (self.top / "robots.txt").unlink()


class 비밀(unittest.TestCase):
    def test_키처럼_보이는_글자가_없다(self):
        mine = os.environ.get("GENRANK_API_KEY", "").strip()
        for p in ROOT.rglob("*"):
            rel = p.relative_to(ROOT).as_posix()
            if not p.is_file() or rel.startswith((".git/", ".cache/")) or p.suffix in {".png", ".woff2", ".ttf", ".pyc", ".webm"}:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            self.assertNotRegex(text, r"grk_[A-Za-z0-9_-]{8,}", rel)
            self.assertFalse(len(mine) > 8 and mine in text, f"{rel}에 키가 들어 있다")

    def test_올리지_않을_것(self):
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").split()
        for name in (".env", ".cache/", ".build/"):
            self.assertIn(name, ignore)


if __name__ == "__main__":
    unittest.main(verbosity=2 if "-v" in sys.argv else 1)
