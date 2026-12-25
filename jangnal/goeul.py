"""고을 규칙표(data/goeul.txt)를 읽고, 글에서 어느 고을을 불렀는지 찾는다.

이름이 다른 말에 묻히는 일이 많아서(창의'성', 보'여주'다, '고양'이) 네 단계로 거른다.
  1. 앞 글자가 한글이면 이름으로 보지 않는다. '경북의성', '국립칠곡숲체원'처럼 붙여 쓰는 앞말만 예외.
  2. 규칙표의 '빼기'에 걸리면 버린다.
  3. '분명할때'가 있는 고을은 거기 적힌 꼴로 나올 때만 센다.
  4. 그래도 애매하면 나란히 적힌 이웃을 본다. '공주·부여·예산'의 예산은 고을이다.
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

TABLE = Path(__file__).resolve().parent.parent / "data" / "goeul.txt"

SIDO = {
    "경기": r"경기도?",
    "강원": r"강원(?:특별자치도|도)?",
    "충북": r"(?:충북|충청북도)",
    "충남": r"(?:충남|충청남도)",
    "전북": r"(?:전북(?:특별자치도)?|전라북도)",
    "전남": r"(?:전남(?:광주통합특별시)?|전라남도)",
    "경북": r"(?:경북|경상북도)",
    "경남": r"(?:경남|경상남도)",
    "제주": r"제주(?:특별자치도|도)?",
    "부산": r"부산(?:광역시|시)?",
    "대구": r"대구(?:광역시|시)?",
    "인천": r"인천(?:광역시|시)?",
    "울산": r"울산(?:광역시|시)?",
}
LINK = r"\s*(?:[,·ㆍ・/&~\-–—→]|와|과|및|그리고)\s*"
BETWEEN = re.compile(rf"(?:군|시|읍)?{LINK}")
GLUE = r"국립|시립|도립|군립|공립|\d회"  # 붙여 써도 되는 앞말: '국립칠곡숲체원', '제16회산청목화축제'
CLAN = re.compile(r"\s?(?![날글솜말맵불아])[가-힣]씨(?!앗|유)")  # '순천 김씨', '전주 이씨'는 고을이 아니라 집안. '여수 날씨'는 고을
SHORT = 3  # 세 글자 이하 명소는 띄어쓰기 없이 붙어 있을 때만 인정한다


@dataclass
class Town:
    id: str
    name: str
    kind: str  # 시, 군, 도시
    sido: str
    label: str
    marks: list[str] = field(default_factory=list)
    shared: list[str] = field(default_factory=list)
    twins: list[str] = field(default_factory=list)
    masks: list[str] = field(default_factory=list)
    only: list[str] = field(default_factory=list)

    @property
    def full(self) -> str:
        return self.name if self.kind == "도시" else self.name + self.kind


@dataclass
class Hit:
    by_name: bool = False
    marks: set[str] = field(default_factory=set)
    shared: set[str] = field(default_factory=set)
    maybe: bool = False
    pos: int = -1

    @property
    def called(self) -> bool:
        return self.by_name or bool(self.marks)


KEYS = {"명소": "marks", "걸침": "shared", "같은이름": "twins", "빼기": "masks", "분명할때": "only"}
PICTURES = re.compile("[\U0001F000-\U0001FAFF\u2190-\u21FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]")  # 답변에 섞인 그림 글자
CELL = "\u2003"  # 표의 칸 사이. 찾을 때는 띄어쓰기로 치고, 옮겨 적을 때는 세로줄로 되돌린다
# 답변 원문에 들어 있지만 AI가 한 말은 아닌 것
NOT_SAID = re.compile(
    r"^[ \t]*\[\d+\][ \t]*\[.*\]\(https?:.*$"               # 네이버 AI탭 끝에 붙는 출처 글의 제목들
    r"|^[ \t]*AI 답변으로 정확하지 않은 정보가 포함될 수 있어요\..*$"
    r"|\s?\(\[[^\]\s]+\]\(https?:[^)]*\)\)"                 # ChatGPT가 문장 끝에 붙이는 ([주소](…))
    r"|\[강조 표시 (?:시작|끝)\]|(?<![\w/])_[A-Za-z0-9_-]{14,}",  # 구글 AI 개요를 글로 옮길 때 남은 표시
    re.M,
)


def load(path: Path = TABLE) -> dict[str, Town]:
    towns: dict[str, Town] = {}
    now = None
    for no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw.startswith(" "):
            m = re.fullmatch(r"(\S+) (\S+) (시|군|도시) (\S+)(?: \((.+)\))?", raw.strip())
            if not m:
                raise ValueError(f"goeul.txt {no}줄: 첫 줄 모양이 아닙니다: {raw}")
            name, tid, kind, sido, label = m.groups()
            if tid in towns:
                raise ValueError(f"goeul.txt {no}줄: 주소말이 겹칩니다: {tid}")
            now = towns[tid] = Town(tid, name, kind, sido, label or name)
            continue
        key, _, rest = raw.strip().partition(" ")
        if key not in KEYS or now is None:
            raise ValueError(f"goeul.txt {no}줄: 모르는 항목입니다: {raw}")
        getattr(now, KEYS[key]).extend(w.strip() for w in rest.split(",") if w.strip())
    return towns


def clean(text: str) -> str:
    """AI가 한 말만 남긴다. 출처 목록, 마크다운 기호, 주소를 걷어 내고 줄바꿈은 남긴다."""
    text = NOT_SAID.sub("", unicodedata.normalize("NFC", html.unescape(text or "")))
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(?:https?://|www\.)\S+", " ", text)
    text = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]|【[^】]*】", "", text)  # 각주 번호
    text = re.sub(r"[*_`\\]+", "", PICTURES.sub(lambda m: "→" if m.group() in "→➡" else "", text))
    text = re.sub(r"[#>]+", " ", text).replace("|", CELL)
    return re.sub(r"[ \t ​]+", " ", text)


def _is_hangul(ch: str) -> bool:
    return "가" <= ch <= "힣"


def _loose(pattern: str) -> str:
    """띄어쓰기는 있어도 없어도, 가운뎃점은 쉼표나 '와/과'여도 맞게."""
    return pattern.replace(" ", r"\s*").replace("·", LINK)


def _squeeze(text: str) -> tuple[str, list[int]]:
    """띄어쓰기와 가운뎃점을 없앤 글과, 각 글자의 원래 자리."""
    chars, where = [], []
    for i, ch in enumerate(text):
        if ch.isspace() or ch in "·ㆍ・":
            continue
        chars.append(ch.lower())
        where.append(i)
    return "".join(chars), where


def _index(words) -> dict[str, list[str]]:
    table = defaultdict(list)
    for w in words:
        table[w[:2]].append(w)
    return table


class Finder:
    def __init__(self, towns: dict[str, Town] | None = None):
        self.towns = towns or load()
        self.by_name: dict[str, list[Town]] = defaultdict(list)
        self.mask: dict[str, re.Pattern] = {}
        self.sure: dict[str, re.Pattern] = {}
        self.lead: dict[str, re.Pattern] = {}
        self.word: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
        for t in self.towns.values():
            self.by_name[t.name].append(t)
            if t.masks:
                self.mask[t.id] = re.compile("|".join(_loose(m) for m in t.masks))
            self.lead[t.id] = re.compile(rf"(?:{SIDO.get(t.sido, t.sido)}|{GLUE})$")
            if t.only:
                forms = [_loose(o) for o in t.only]
                if sum(o.name == t.name for o in self.towns.values()) == 1:  # '고성군'과 '광주시'는 둘씩이라 이것만으로는 모른다
                    forms.append(rf"{t.name}(?:{'시|특별자치시' if t.kind == '도시' else t.kind})(?!대|작|간)")
                if t.sido in SIDO:
                    forms.append(SIDO[t.sido] + rf"\s*{t.name}")
                self.sure[t.id] = re.compile(rf"(?<![가-힣])(?:{'|'.join(forms)})")
            for kind, words in (("명소", t.marks), ("걸침", t.shared + t.twins)):
                for w in words:
                    self.word[_squeeze(w)[0]].append((t.id, kind, w))
        self.name_index = _index(self.by_name)
        self.word_index = _index(self.word)

    # ── 이름 ──

    def _names(self, text: str):
        """이름이 나온 자리마다 (시작, 끝, 확실한 고을들, 애매한 고을들)."""
        spans_mask: dict[str, list[tuple[int, int]]] = {}
        spans_sure: dict[str, list[tuple[int, int]]] = {}

        def inside(cache, patterns, tid, s, e):
            if tid not in patterns:
                return False
            if tid not in cache:
                cache[tid] = [m.span() for m in patterns[tid].finditer(text)]
            return any(a < e and s < b for a, b in cache[tid])

        for i in range(len(text) - 1):
            for name in self.name_index.get(text[i : i + 2], ()):
                if not text.startswith(name, i):
                    continue
                end, sure, maybe = i + len(name), set(), set()
                glued = i > 0 and _is_hangul(text[i - 1])
                for t in self.by_name[name]:
                    if glued and not self.lead[t.id].search(text[max(0, i - 12) : i]):
                        continue
                    if CLAN.match(text, end):
                        continue
                    if inside(spans_mask, self.mask, t.id, i, end):
                        continue
                    if not t.only or inside(spans_sure, self.sure, t.id, i, end):
                        sure.add(t.id)
                    else:
                        maybe.add(t.id)
                if sure or maybe:
                    yield [i, end, sure, maybe]

    def _settle(self, text: str, found: list) -> None:
        """나란히 적힌 이름끼리 묶어, 확실한 이웃이 있으면 애매한 이름도 고을로 본다."""
        runs, run = [], []
        for item in found:
            if run and BETWEEN.fullmatch(text[run[-1][1] : item[0]]):
                run.append(item)
            else:
                run = [item]
                runs.append(run)
        for run in runs:
            sidos = Counter()
            for _, _, sure, _ in run:
                if len(sure) == 1:
                    sidos[self.towns[next(iter(sure))].sido] += 1
            for item in run:
                ids = item[2] | item[3]
                near = sidos.copy()
                if len(item[2]) == 1:
                    near[self.towns[next(iter(item[2]))].sido] -= 1
                if len(ids) > 1:  # 고성(강원·경남), 광주(광역시·경기): 이웃 고을의 시도로 가른다
                    score = {i: near[self.towns[i].sido] + (near["전남"] if i == "gwangju" else 0) for i in ids}
                    best = max(score.values())
                    winners = [i for i in ids if score[i] == best]
                    if best > 0 and len(winners) == 1:
                        item[2], item[3] = {winners[0]}, set()
                elif item[3] and sum(near.values()) > 0:
                    item[2], item[3] = item[2] | item[3], set()

    # ── 전체 ──

    def find(self, raw: str) -> tuple[dict[str, Hit], str]:
        """{고을: Hit}와, 자리(pos)를 셀 때 쓴 다듬은 글을 돌려준다."""
        text = clean(raw)
        hits: dict[str, Hit] = defaultdict(Hit)

        def at(hit: Hit, pos: int):
            if hit.pos < 0 or pos < hit.pos:
                hit.pos = pos

        found = list(self._names(text))
        self._settle(text, found)
        for start, _, sure, maybe in found:
            for tid in sure:
                hits[tid].by_name = True
                at(hits[tid], start)
            for tid in maybe:
                hits[tid].maybe = True

        spans: dict[str, list[tuple[int, int]]] = {}

        def masked(tid):
            if tid not in spans:
                spans[tid] = [m.span() for m in self.mask[tid].finditer(text)]
            return spans[tid]

        tight, where = _squeeze(text)
        for i in range(len(tight) - 1):
            for w in self.word_index.get(tight[i : i + 2], ()):
                if not tight.startswith(w, i):
                    continue
                start, last = where[i], where[i + len(w) - 1]
                if len(w) <= SHORT:
                    if last - start + 1 != len(w) or (start > 0 and _is_hangul(text[start - 1])):
                        continue
                for tid, kind, shown in self.word[w]:
                    if tid in self.mask and any(a <= start < b for a, b in masked(tid)):
                        continue
                    if kind == "명소":
                        hits[tid].marks.add(shown)
                        at(hits[tid], start)
                    else:
                        hits[tid].shared.add(shown)
        return dict(hits), text


BULLET = re.compile(r"^[\s\-•·▪◦●○■□▶►✔✅☑️0-9.)(]+")


def quote(text: str, pos: int, width: int = 64) -> str:
    """pos가 들어 있는 줄을 짧게 옮긴다. 원문은 링크로 보게 하고 여기서는 맛만 보인다."""
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    line = text[start : end if end >= 0 else len(text)]
    at = pos - start
    lead = len(line) - len(BULLET.sub("", line))
    line, at = line[lead:].rstrip(), max(0, at - lead)
    if end >= 0 and len(line) < 20:  # 제목뿐인 줄이면 이어지는 설명까지
        after = (BULLET.sub("", x).strip() for x in text[end + 1 :].split("\n", 5)[:5])
        line += next((f": {x}" for x in after if len(x) >= 12 and not x.startswith(line)), "")
    left, right = 0, len(line)
    if len(line) > width:
        left = max(0, min(at - width // 3, len(line) - width))
        if left:
            cut = line.find(" ", left)
            left = cut + 1 if 0 <= cut < at else left
        right = min(len(line), left + width)
        if right < len(line):
            cut = line.rfind(" ", at + 1, right)
            right = cut if cut > at else right
    cells = [c.strip(" ,") for c in line[left:right].split(CELL)]
    return ("…" if left else "") + " | ".join(c for c in cells if c) + ("…" if right < len(line) else "")
