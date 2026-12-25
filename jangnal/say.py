"""센 숫자를 우리말 문장으로. 모든 숫자는 data/genrank.json에서 온다."""

from __future__ import annotations

import re

# GenRank.com 화면이 부르는 이름. API의 name은 'GPT-6 Luna'처럼 모델 이름이라 처음 보는 사람은 모른다
SERVICE = {"openai/": "ChatGPT", "google/": "Gemini", "anthropic/": "Claude", "serpapi/naver-ai-overview": "네이버 AI 브리핑",
           "serpapi/naver-ai-mode": "네이버 AI탭", "serpapi/google-ai-overview": "구글 AI 개요"}
NUMBER_WORD = {1: "하나", 2: "둘", 3: "셋", 4: "넷", 5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉", 10: "열"}
_LAST_DIGIT = {"0": True, "1": True, "2": False, "3": True, "4": False, "5": False, "6": True, "7": True, "8": True, "9": False}


def _batchim(word: str) -> tuple[bool, bool]:
    """(받침이 있나, 그 받침이 ㄹ인가)"""
    w = re.sub(r"[^가-힣0-9A-Za-z]+$", "", word)
    if not w:
        return False, False
    ch = w[-1]
    if "가" <= ch <= "힣":
        tail = (ord(ch) - 0xAC00) % 28
        return tail > 0, tail == 8
    if ch.isdigit():
        return _LAST_DIGIT[ch], ch in "178"
    return ch.lower() in "lmnr", ch.lower() == "l"


def josa(word: str, pair: str) -> str:
    """josa('의성', '은/는') → '의성은'"""
    first, second = pair.split("/")
    has, rieul = _batchim(word)
    if pair == "으로/로":
        return word + (first if has and not rieul else second)
    return word + (first if has else second)


def has_tail(word: str) -> bool:
    return _batchim(word)[0]


def count_word(n: int) -> str:
    return NUMBER_WORD.get(n, f"{n}곳")


def comma(n: int) -> str:
    return f"{n:,}"


def service(model: dict) -> str:
    return next((name for head, name in SERVICE.items() if model["id"].startswith(head)), model["name"])


def other_way(stat: dict) -> dict | None:
    """0번인 고을이, 우리가 세지 않은 다른 질문에는 나왔다면 그 이름과 질문. '전북 축제'처럼 지역을 대고 물은 질문은 치지 않는다."""
    if stat["called"]:
        return None
    return next(({**e, "ask": q} for e in stat["elsewhere"] for q in e["asked"] if not q["pinned"]), None)


def korean_day(iso: str) -> str:
    """'2026-12-20' → '12월 20일'"""
    _, m, d = iso.split("-")
    return f"{int(m)}월 {int(d)}일"


class Teller:
    """고을 하나에 대해 할 말을 고른다."""

    def __init__(self, data: dict, towns: dict, near: dict, fresh: bool = True):
        self.data = data
        # 지금 가진 횟수가 정말 이번 주 것일 때만 '이번 주'라고 한다. 새 측정을 못 옮겼으면 언제 센 것인지 날짜로 말한다
        self.week_word = "이번 주" if fresh else f"{korean_day(data['week_start'])} 주"
        self.towns = towns
        self.near = near  # 고을 → (이웃 고을, km)
        order = list(SERVICE.values())
        self.models = sorted(data["models"], key=lambda m: order.index(service(m)) if service(m) in order else len(order))
        self.model_name = {m["id"]: service(m) for m in data["models"]}
        self.ai = count_word(len(data["models"]))
        self.looked_back = data["pool"].get("recent_names", 0) > 0  # 최근 4주 이름 목록까지 대 봤나

    def label(self, tid: str) -> str:
        return self.towns[tid].label

    def stat(self, tid: str) -> dict:
        return self.data["towns"][tid]

    def month(self, tid: str) -> bool:
        """4주 내내 0번. 이번 주 답변에도, GenRank.com이 최근 4주 답변에서 뽑은 이름 목록에도 없다."""
        s = self.stat(tid)
        return self.looked_back and s["called"] == 0 and s["recent_4w"] == 0

    def other_way(self, tid: str) -> dict | None:
        return other_way(self.stat(tid))

    def callers(self, tid: str) -> list[str]:
        by = self.stat(tid)["by_model"]
        return [self.model_name[m["id"]] for m in self.models if by.get(m["id"])]

    def top_shared(self, tid: str) -> tuple[str, int] | None:
        shared = {w: n for w, n in self.stat(tid)["shared"].items() if w in self.towns[tid].shared}
        if not shared:
            return None
        return max(shared.items(), key=lambda x: (x[1], x[0]))

    def line(self, tid: str) -> str:
        """일력에 적는 한 문장."""
        s, me = self.stat(tid), self.label(tid)
        if s["called"] == 0:
            zero = f"{josa(me, '은/는')} {'4주 내내 ' if self.month(tid) else ''}0번입니다."
            hill = self.top_shared(tid)
            if hill and hill[1] >= 3:
                return f"{self.week_word}에 {josa(hill[0], '은/는')} {hill[1]}번 불렸는데, 거기 걸친 {zero}"
            if tid in self.near:
                other, km = self.near[tid]
                where = "옆" if km <= 35 else "가까운"
                return f"{self.week_word}에 {where} {josa(self.label(other), '은/는')} {self.stat(other)['called']}번 불렸는데, {zero}"
            nowhere = f"{self.week_word} 답변 {comma(self.data['pool']['answers'])}건 어디에도 {me} 이름이 없습니다."
            return f"{nowhere} 4주 내내 0번입니다." if self.month(tid) else nowhere
        if s["by_name"] == 0:
            mark = max(s["marks"].items(), key=lambda x: x[1])[0]
            as_what = f"{mark} 같은 명소로" if len(s["marks"]) > 1 else josa(mark, "으로/로")
            return f"{as_what} {s['called']}번 불렸을 뿐, {me} 이름은 안 나왔습니다."
        who, asked = self.callers(tid), self.asked_for(tid)
        top, most = asked[0]
        if s["called"] == 1:
            return f"딱 한 번, {josa(who[0], '이/가')} “{top['text']}”에 답할 때 불렸습니다."
        only = f" 부른 AI는 {who[0]}뿐입니다." if len(who) == 1 else ""
        if len(asked) == 1:
            return f"{s['called']}번 모두 “{top['text']}”의 답에서 불렸습니다.{only}"
        if most >= 3 or most * 2 > s["called"]:
            return f"질문 {len(asked)}가지에 {s['called']}번 불렸고, “{top['text']}”에서 가장 많이 나왔습니다.{only}"
        return f"질문 {len(asked)}가지에 {s['called']}번 불렸습니다.{only}"

    def asked_for(self, tid: str) -> list[tuple[dict, int]]:
        """이 고을이 나온 질문과 횟수. AI가 이 고을을 무엇으로 떠올리는지 보이게, 많이 나온 질문 먼저."""
        found = [(q, q["towns"][tid]) for q in self.data["questions"] if tid in q["towns"]]
        return sorted(found, key=lambda x: (-x[1], sum(x[0]["towns"].values()), x[0]["slug"]))

    def recent(self, tid: str) -> str:
        """0번인 고을이 앞선 주에는 나왔는지. 4주 내내 0번이면 위 문장에 이미 있다."""
        s = self.stat(tid)
        if s["called"] or not s["recent_4w"]:
            return ""
        return "앞선 3주 사이에는 이름이 나온 적이 있습니다."
