"""공공데이터포털의 표준데이터 세 가지를 내려받아 이 사이트에 필요한 만큼만 추린다.

    python tools/refresh_public.py            # 새로 받아서 data/markets.json, data/walks.json 갱신
    python tools/refresh_public.py --from 폴더  # 이미 받아 둔 원본 JSON으로

로그인이나 키는 필요 없다. 포털 화면의 '다운로드' 단추와 같은 주소를 쓴다.
원본은 한 해에 한 번쯤 바뀌므로 매주 돌릴 필요는 없다.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
import zlib
from collections import defaultdict
from http.cookiejar import CookieJar
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jangnal.goeul import load  # noqa: E402

PORTAL = "https://www.data.go.kr"
SETS = {
    "market": ("15012894", "전국전통시장표준데이터"),
    "trail": ("15017321", "전국길관광정보표준데이터"),
    "sight": ("15021141", "전국관광지정보표준데이터"),
}
SIDO_FULL = {
    "경기도": "경기", "강원특별자치도": "강원", "강원도": "강원", "충청북도": "충북", "충청남도": "충남",
    "전북특별자치도": "전북", "전라북도": "전북", "전라남도": "전남", "전남광주통합특별시": "전남",
    "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주", "서울특별시": "서울", "부산광역시": "부산",
    "대구광역시": "대구", "인천광역시": "인천", "광주광역시": "광주", "대전광역시": "대전", "울산광역시": "울산",
    "세종특별자치시": "세종",
}
GWANGJU_GU = {"동구", "서구", "남구", "북구", "광산구"}
# 원본에 주소가 빠진 장. 시장 이름의 읍·면으로 어느 고을인지 분명한 것만 적는다.
NO_ADDRESS = {"안덕시장": "경상북도 청송군 안덕면", "해평공설시장": "경상북도 구미시 해평면"}
RENAME = {"순천시아랫장": "순천 아랫장", "웃장": "순천 웃장", "운수대통 생거진천전통시장": "생거진천전통시장"}


# ── 내려받기 ──

def download(pk: str) -> list[dict]:
    jar = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    page = f"{PORTAL}/data/{pk}/standard.do"
    jar.addheaders = [("User-Agent", "Mozilla/5.0"), ("Referer", page)]
    jar.open(page, timeout=60).read()
    jar.addheaders += [("X-Requested-With", "XMLHttpRequest"), ("Accept", "application/json")]

    def get(path, **params):
        with jar.open(f"{PORTAL}{path}?{urllib.parse.urlencode(params, doseq=True)}", timeout=180) as r:
            return json.load(r)

    head = get("/download/columList.json", pk=pk, ext="JSON")
    cols = [(c["columCode"], c["columNm"]) for c in head["columList"]]
    total, per, rows = int(head["totalCount"]), 10000, []
    for page_no in range(1, math.ceil(total / per) + 1):
        rows += get("/download/standard.json", publicDataPk=pk, colNmList=head["tableVO"]["colNmList"],
                    totalCount=total, svcTableNm=head["tableVO"]["svcTableNm"], perPage=per, page=page_no)
        time.sleep(1)
    return [{ko: row.get(en) or "" for en, ko in cols} for row in rows]


# ── 추리기 ──

class Placer:
    """주소를 고을(시·군)이나 큰 도시로 바꾼다."""

    def __init__(self):
        self.towns = load()
        self.key = {}
        for t in self.towns.values():
            self.key[(t.sido, t.full if t.kind != "도시" else "")] = t.id

    def __call__(self, *addresses: str) -> str | None:
        for a in addresses:
            w = (a or "").split()
            if not w or w[0] not in SIDO_FULL:
                continue
            sido, second = SIDO_FULL[w[0]], w[1] if len(w) > 1 else ""
            if w[0] == "전남광주통합특별시" and second in GWANGJU_GU:
                return "gwangju"
            hit = self.key.get((sido, second)) or self.key.get((sido, ""))
            if hit:
                return hit
        return None


def number(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def tidy_name(raw: str) -> str:
    name = re.sub(r"\((?:유|주)\)", "", raw)
    name = re.sub(r"\s*\([^)]*\)\s*", "", name).strip()
    name = re.sub(r"\s+", " ", name) or raw
    return RENAME.get(name, name)


def markets(rows: list[dict], place: Placer) -> dict:
    out, lost = [], []
    for r in rows:
        raw = r["시장명"].strip()
        address = r["소재지지번주소"].strip() or r["소재지도로명주소"].strip() or NO_ADDRESS.get(raw, "")
        town = place(r["소재지지번주소"], r["소재지도로명주소"], NO_ADDRESS.get(raw, ""))
        if not town:
            lost.append(raw)
            continue
        cycle = r["시장개설주기"]
        days = sorted({int(d) % 10 for d in re.findall(r"(\d+)일", cycle)})
        lat, lng = number(r["위도"]), number(r["경도"])
        if lat is not None and not (33 <= lat <= 39 and 124 <= lng <= 132):
            lat = lng = None
        item = {
            "id": f"{town}-{zlib.crc32((raw + address).encode()) & 0xFFFFFF:06x}",
            "town": town,
            "name": tidy_name(raw),
            "days": days,
            "address": address,
            "lat": lat and round(lat, 5),
            "lng": lng and round(lng, 5),
            "shops": int(number(r["점포수"]) or 0) or None,
            "since": int(number(r["개설연도"]) or 0) or None,
            "goods": [g for g in r["취급품목"].split("+") if g],
            "parking": r["주차장보유여부"] == "Y",
            "toilet": r["공중화장실보유여부"] == "Y",
        }
        if not days:  # 날마다 여는 시장은 이름과 자리만 쓴다
            item = {k: item[k] for k in ("id", "town", "name", "days", "address", "lat", "lng")}
        out.append(item)
    out.sort(key=lambda m: (m["town"], m["days"], m["name"]))
    out = list({m["id"]: m for m in out}.values())  # 이름과 주소가 똑같이 두 번 적힌 줄은 하나로
    stamp = max(r["데이터기준일자"] for r in rows)
    return {"source": SETS["market"][1], "portal": f"{PORTAL}/data/{SETS['market'][0]}/standard.do",
            "as_of": stamp, "markets": out, "unplaced": lost}


def centers(items: list[dict]) -> dict[str, list[float]]:
    spots = defaultdict(list)
    for m in items:
        if m["lat"]:
            spots[m["town"]].append((m["lat"], m["lng"]))
    return {t: [round(sum(x) / len(x), 4) for x in zip(*v)] for t, v in sorted(spots.items())}


def km(a, b) -> float:
    (la1, lo1), (la2, lo2) = ((math.radians(x) for x in p) for p in (a, b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def one_line(s: str, width: int) -> str:
    s = re.sub(r"\s+", " ", (s or "").replace("，", ", ")).strip()
    if len(s) <= width:
        return s
    cut = max(s.rfind(ch, 0, width) for ch in (". ", ", ", " "))
    return s[: cut if cut > width // 2 else width].rstrip(" ,.") + "…"


def walks(trails: list[dict], sights: list[dict], place: Placer, center: dict) -> dict:
    out: dict[str, dict] = defaultdict(lambda: {"walks": [], "sights": []})
    seen = set()
    for r in trails:
        town = place(r["시작지점소재지지번주소"], r["시작지점도로명주소"])
        length = number(re.sub(r"[^\d.]", "", r["총길이"]))
        name = one_line(r["길명"], 40)
        if not town or not length or not 0.8 <= length <= 15 or (town, name) in seen:
            continue
        seen.add((town, name))
        time_text = one_line(r["총소요시간"], 14)
        out[town]["walks"].append({
            "name": name, "km": round(length, 1), "time": time_text if re.search("시간|분", time_text) else "",  # '3'처럼 단위가 없으면 뺀다
            "start": one_line(r["시작지점명"], 24), "course": one_line(r["경로정보"].replace("+", " → "), 90),
            "about": one_line(r["길소개"], 90),
        })
    for r in sights:
        town = place(r["소재지지번주소"], r["소재지도로명주소"])
        lat, lng = number(r["위도"]), number(r["경도"])
        about = one_line(r["관광지소개"], 90).replace("었따", "었다")
        name = one_line(r["관광지명"], 30)
        if not town or not lat or len(about) < 8 or (town, name) in seen:
            continue
        if town in center and km((lat, lng), center[town]) > 60:  # 좌표가 다른 고을로 찍힌 것
            continue
        seen.add((town, name))
        out[town]["sights"].append({"name": name, "about": about, "lat": round(lat, 5), "lng": round(lng, 5)})
    for v in out.values():
        v["walks"].sort(key=lambda w: (not w["about"], abs(w["km"] - 4)))
        v["walks"] = v["walks"][:6]
        v["sights"] = v["sights"][:12]
    return {
        "sources": [{"name": SETS[k][1], "portal": f"{PORTAL}/data/{SETS[k][0]}/standard.do"} for k in ("trail", "sight")],
        "as_of": max(r["데이터기준일자"] for r in trails),
        "towns": dict(sorted(out.items())),
    }


def save(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    tmp.replace(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="folder")
    folder = ap.parse_args().folder
    raw = {}
    for key, (pk, name) in SETS.items():
        if folder:
            raw[key] = json.loads((Path(folder) / f"{key}.json").read_text(encoding="utf-8"))["records"]
        else:
            raw[key] = download(pk)
        print(f"{name}: {len(raw[key])}줄")
    place = Placer()
    m = markets(raw["market"], place)
    m["centers"] = centers(m["markets"])
    save(ROOT / "data" / "markets.json", m)
    w = walks(raw["trail"], raw["sight"], place, m["centers"])
    save(ROOT / "data" / "walks.json", w)
    fixed = [x for x in m["markets"] if x["days"]]
    print(f"정기시장 {len(fixed)}곳 / 날마다 여는 시장 {len(m['markets']) - len(fixed)}곳 / 자리를 못 찾은 시장 {m['unplaced']}")
    print(f"고을 {len(m['centers'])}곳의 가운데 자리 / 길·관광지가 있는 고을 {len(w['towns'])}곳")


if __name__ == "__main__":
    main()
