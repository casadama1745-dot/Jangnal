"""견본 API. GenRank.com API v2 문서의 응답 모양을 그대로 흉내 낸다.

키 없이 fetch.py --sample과 test.py를 돌리는 데 쓴다. 질문·답변·숫자는 모두 지어낸 것이고
실제 AI 서비스의 답이 아니다. 그래서 AI 이름도 '견본 AI 1'처럼 적는다.
"""

from __future__ import annotations

import json
import random
import urllib.parse

from jangnal.goeul import load

WEEK = "2026-12-20"
VERSION = "7.2"
MODELS = [f"sample/ai-{i}" for i in range(1, 7)]
TOWNS = load()

# (분류 key, 이름, 부모, 질문들)
TREE = [
    ("places", "장소 및 위치", None, []),
    ("places-attractions", "관광 명소", "places", [
        "주말에 가볼 만한 국내 여행지 추천해 줘", "겨울에 가기 좋은 국내 여행지 어디야?", "부모님 모시고 갈 만한 여행지 추천해 줘",
        "사람 적고 조용한 국내 여행지 추천해 줘", "기차로 가기 좋은 국내 여행지 추천해 줘", "아이와 가볼 만한 곳 추천해 줘",
        "혼자 여행하기 좋은 국내 여행지 어디야?", "드라이브하기 좋은 곳 추천해 줘", "당일치기 여행지 추천해 줘",
        "가을 단풍 명소 추천해 줘", "봄 벚꽃 명소 어디가 좋아?", "여름휴가지로 좋은 국내 여행지 추천해 줘",
        "사진 찍기 좋은 국내 명소 추천해 줘", "연인과 1박 2일 여행지 추천해 줘", "부산 가볼 만한 곳 추천해 줘", "외국인에게 추천할 관광지는?",
    ]),
    ("places-mountains", "산 및 등산로", "places", [
        "초보자가 오르기 좋은 산 추천해 줘", "겨울 눈꽃 산행지 추천해 줘", "당일치기 등산 코스 추천해 줘", "단풍이 예쁜 산 어디야?",
        "국내 명산 추천해 줘", "부모님과 걷기 좋은 둘레길 추천해 줘", "일출 보기 좋은 산 추천해 줘",
    ]),
    ("places-beaches", "해변", "places", [
        "조용한 해변 추천해 줘", "겨울 바다 보기 좋은 곳 추천해 줘", "아이와 갈 해수욕장 추천해 줘", "일몰이 예쁜 바닷가 추천해 줘",
        "서핑하기 좋은 해변 어디야?", "차박하기 좋은 바닷가 추천해 줘",
    ]),
    ("places-islands", "섬", "places", ["배 타고 가볼 만한 섬 추천해 줘", "걷기 좋은 섬 여행지 추천해 줘", "당일치기 섬 여행지 추천해 줘"]),
    ("places-hotsprings", "온천", "places", ["국내 온천 추천해 줘", "겨울에 가족과 갈 온천 추천해 줘", "일본 온천 여행지 추천해 줘"]),
    ("places-markets", "전통시장", "places", ["구경하기 좋은 전통시장 추천해 줘", "먹거리 많은 시장 어디야?", "시골 장터 분위기 나는 시장 추천해 줘"]),
    ("places-temples", "사찰", "places", ["겨울에 가기 좋은 사찰 추천해 줘", "산속 조용한 절 여행지 추천해 줘", "천년 고찰 명소 추천해 줘"]),
    ("places-gardens", "수목원 및 정원", "places", ["가볼 만한 수목원 추천해 줘", "꽃구경하기 좋은 정원 추천해 줘"]),
    ("places-lakes", "호수 및 폭포", "places", ["산책하기 좋은 호수 추천해 줘", "출렁다리 명소 추천해 줘", "시원한 계곡 추천해 줘", "폭포 명소 추천해 줘"]),
    ("places-villages", "마을", "places", ["한옥마을 여행지 추천해 줘", "벽화마을 추천해 줘", "농촌 체험마을 추천해 줘"]),
    ("places-heritage", "유적 및 유산", "places", ["역사 여행지 추천해 줘", "아이와 갈 만한 유적지 추천해 줘", "서원이나 고택 여행지 추천해 줘"]),
    ("places-studycafe", "스터디카페", "places", ["조용한 스터디카페 추천해 줘"]),
    ("events", "이벤트 및 경험", None, []),
    ("events-culture", "문화 이벤트", "events", [
        "겨울 축제 추천해 줘", "봄꽃 축제 추천해 줘", "특산물 축제 추천해 줘", "아이와 갈 만한 축제 추천해 줘", "전국에서 유명한 지역 축제 알려줘",
    ]),
    ("events-games", "게임 이벤트", "events", ["올해 가장 큰 게임 이벤트는 뭐야?"]),
    ("activities", "활동 및 실천", None, []),
    ("activities-outdoor", "야외 활동", "activities", [
        "별 보기 좋은 캠핑장 추천해 줘", "글램핑하기 좋은 곳 추천해 줘", "해돋이 명소 추천해 줘", "트레킹 코스 추천해 줘", "여행용 캐리어 브랜드 추천해 줘",
    ]),
    ("activities-spiritual", "영적 및 종교 활동", "activities", ["템플스테이 하기 좋은 절 추천해 줘"]),
    ("services", "서비스", None, []),
    ("services-travel", "여행 서비스", "services", ["여행사 추천해 줘", "숙소 예약 앱 추천해 줘"]),
    ("organizations", "조직", None, []),
    ("organizations-support", "고객 지원", "organizations", ["고객센터 친절하기로 유명한 회사 어디야?"]),
]

# 견본에서 자주 불리는 고을. 적지 않은 곳은 드물게, SILENT는 아예 안 불린다.
WEIGHT = {
    "gangneung": 40, "gyeongju": 38, "jeonju": 30, "yeosu": 26, "sokcho": 26, "jeju": 24, "seogwipo": 20, "suncheon": 18, "andong": 17,
    "tongyeong": 16, "damyang": 15, "pyeongchang": 15, "danyang": 14, "yangyang": 13, "taean": 11, "namhae": 11, "geoje": 11, "pohang": 10,
    "gapyeong": 10, "chuncheon": 10, "boseong": 8, "yeongju": 7, "gongju": 7, "buyeo": 7, "gunsan": 7, "hadong": 6, "gurye": 6, "ganghwa": 6,
    "paju": 6, "pocheon": 5, "yangpyeong": 5, "suwon": 5, "taebaek": 5, "samcheok": 5, "donghae": 5, "boryeong": 5, "buan": 4, "gochang": 4,
    "haenam": 4, "wando": 4, "mokpo": 4, "jecheon": 4, "hwacheon": 4, "inje": 4, "wonju": 4, "mungyeong": 4, "uljin": 3, "ulleung": 3,
    "namwon": 3, "asan": 3, "cheongsong": 2, "bonghwa": 2, "sinan": 3, "jindo": 2, "hapcheon": 2, "changnyeong": 2, "yeongdeok": 2,
    "yeongwol": 3, "jeongseon": 3, "cheorwon": 2, "muju": 3, "gijang": 3, "ulju": 3, "seosan": 3, "yesan": 2, "seocheon": 1, "miryang": 2,
}
SILENT = {
    "uiseong", "yeongyang", "gunwi", "goryeong", "chilgok", "seongju", "uiryeong", "haman", "sancheong", "hamyang", "jangsu", "imsil",
    "jinan", "sunchang", "hampyeong", "yeongam", "jangheung", "jeungpyeong", "jincheon", "eumseong", "goesan", "cheongyang", "gyeryong",
    "yeongdong", "okcheon", "geumsan", "yanggu", "yeoncheon", "muan", "gokseong", "yecheon", "gimcheon", "sangju", "yeongcheon", "gyeongsan",
}
HILLS = [("지리산", "지리산 둘레길은 마을과 숲을 잇는 길이라 천천히 걷기 좋습니다"), ("덕유산", "덕유산은 곤돌라로 눈꽃을 보러 가기 편합니다"),
         ("설악산", "설악산은 사계절 모두 풍경이 뚜렷합니다"), ("소백산", "소백산 능선은 겨울 상고대로 이름났습니다"), ("팔공산", "팔공산은 케이블카가 있어 부담이 적습니다")]
WHY = ["풍경이 좋아 천천히 둘러보기 좋습니다", "주차가 편하고 산책로가 잘 되어 있습니다", "아침 일찍 가면 한적합니다", "근처에 먹거리가 많아 하루 코스로 알맞습니다",
       "계절마다 분위기가 달라 다시 찾는 사람이 많습니다", "가족과 함께 걷기 좋습니다", "사진이 잘 나오는 곳으로 알려져 있습니다"]
TAIL = ["예산은 1인 10만 원 안팎으로 잡으면 넉넉합니다.", "코스를 완주하는 데는 세 시간쯤 걸립니다.", "이동 시간을 보여주는 지도를 함께 확인하세요.",
        "영양 가득한 제철 음식도 챙겨 보세요.", "고양이 카페처럼 쉬어 갈 곳도 있습니다.", "날씨가 추우니 따뜻하게 입으세요."]


def _meta() -> dict:
    return {"language": "ko", "methodology_version": VERSION, "generated_at": "2026-12-24T00:00:00.000Z", "sample": True}


def _category(key: str) -> dict:
    row = next(r for r in TREE if r[0] == key)
    level = 0 if row[2] is None else 1
    return {"key": key, "name_ko": row[1], "name_en": key, "level": level, "geo_mode": "country", "parent_key": row[2],
            "questions": sum(len(r[3]) for r in TREE if key in (r[0], r[2])), "regional_questions": 0, "brands": 0, "leaders": [], "match": None}


def _questions() -> list[tuple[str, str, str]]:
    """(주소말, 질문, 분류)"""
    return [(f"sample-{key}-{i}", text, key) for key, _, _, texts in TREE for i, text in enumerate(texts, 1)]


QUESTIONS = {slug: (text, key) for slug, text, key in _questions()}


def _answer(slug: str, model: str) -> tuple[str, list[dict]]:
    rnd = random.Random(f"{slug}/{model}")
    pool = [t for t in TOWNS.values() if t.kind != "도시" and t.id not in SILENT]
    weights = [WEIGHT.get(t.id, 0.25) for t in pool]
    picked = []
    while len(picked) < rnd.randint(5, 8):
        t = rnd.choices(pool, weights)[0]
        if t not in picked:
            picked.append(t)
    lines, entities = [f"‘{QUESTIONS[slug][0].rstrip('?')}’에 맞는 곳을 골랐습니다.", ""], []
    for n, t in enumerate(picked, 1):
        mark = rnd.choice([m for m in t.marks if t.name not in m] or t.marks)
        lines.append(f"{n}. **{t.label} {mark}** – {rnd.choice(WHY)}.")
        entities.append({"id": f"sample-{t.id}-{n}", "slug": f"sample-{t.id}", "name": f"{t.label} {mark}", "rank": n, "role": "answer"})
    if rnd.random() < 0.3:
        lines.append(f"\n{rnd.choice(HILLS)[1]}.")
    lines.append(f"\n{rnd.choice(TAIL)}")
    return "\n".join(lines), entities


def _result(slug: str) -> dict:
    text, key = QUESTIONS[slug]
    responses, cells, names = [], [], {}
    for m in MODELS:
        rnd = random.Random(f"status/{slug}/{m}")
        empty = rnd.random() < 0.03
        body, entities = ("", []) if empty else _answer(slug, m)
        responses.append({
            "model_id": m, "measured_at": "2026-12-20T02:00:00.000Z", "week_start": WEEK, "route": "direct", "search_location": None,
            "response_text": body, "entities": entities,
            "citations": [{"url": "https://example.com/sample", "domain": "example.com", "title": "견본 출처", "type": "other"}],
            "status": "empty" if empty else "ok",
        })
        for e in entities:
            names[e["id"]] = {"id": e["id"], "slug": e["slug"], "name": e["name"]}
            cells.append({"model_id": m, "trials": 4, "mentions": rnd.randint(1, 4), "mean_rank": 3.0, "cited": None, "entity_id": e["id"]})
    if slug.endswith("-3"):  # 이번 주 원문에는 없지만 앞선 주에 나온 곳
        names["sample-old"] = {"id": "sample-old", "slug": "sample-jinan-old", "name": "진안 마이산"}
        cells.append({"model_id": MODELS[0], "trials": 4, "mentions": 1, "mean_rank": 7.0, "cited": None, "entity_id": "sample-old"})
    return {
        "question": {"id": f"q-{slug}", "slug": slug, "text": text, "status": "active", "replaced_by": None, "region_id": None,
                     "intent": "best", "topic": key, "categories": [key]},
        "week_start": WEEK, "methodology_version": VERSION,
        "models": [{"model_id": m, "name": f"견본 AI {i}", "provider": "sample", "weight": 0.16, "web_search": True, "collection": "api"}
                   for i, m in enumerate(MODELS, 1)],
        "responses": responses,
        "cells_4w": {"from_week": "2026-11-29", "to_week": WEEK, "cells": cells},
        "entities": list(names.values()),
    }


def _regions() -> list[dict]:
    out = [{"id": f"r-{s}", "slug": s, "level": "sido", "parent_id": None, "name_ko": n, "name_en": s, "aliases": [], "leaves": []}
           for s, n in (("gyeongbuk", "경상북도"), ("gangwon", "강원특별자치도"), ("jeonbuk", "전북특별자치도"))]
    for tid, parent in (("gyeongju", "gyeongbuk"), ("andong", "gyeongbuk"), ("gangneung", "gangwon"), ("jeonju", "jeonbuk")):
        out.append({"id": f"r-{tid}", "slug": f"sample-{tid}", "level": "sigungu", "parent_id": f"r-{parent}", "name_ko": TOWNS[tid].full,
                    "name_en": tid, "aliases": [], "leaves": [{"key": "sample-cafe", "published": True, "weeks_measured": 8}]})
    return out


# 고을 이름으로 찾으면 나오는 항목: (이름, 분류 key, 분류 이름, 그 항목이 불린 질문)
FOUND = {
    "의성": [("의성 겨울 축제(견본)", "events-culture", "문화 이벤트", "경북 겨울 축제 추천해 줘"), ("의성(견본 영화)", "content-film", "한국 영화", "볼만한 영화 추천해 줘")],
    "임실": [("임실 눈썰매장(견본)", "places-attractions", "관광 명소", "눈썰매 타기 좋은 곳 어디야?")],
    "금산": [("금산 인삼주(견본)", "products-food", "식품", "선물하기 좋은 술 추천해 줘")],
}


def _entity(q: str, i: int) -> dict:
    name, key, category, _ = FOUND[q][i]
    return {
        "id": f"e-{q}-{i}", "slug": f"sample-{q}-{i}", "name": name, "type": "place", "aliases": [], "website": None, "region_id": None, "parent_entity_id": None,
        "categories": [{"key": key, "name_ko": category, "name_en": key, "level": 1, "geo_mode": "country"}],
        "score_summary": {"inclusion_rate_4w": 0.2, "trials_4w": 24, "mentions_4w": 5, "questions": 1},
    }


def _search(q: str) -> list[dict]:
    return [{**_entity(q, i), "match": {"kind": "name", "score": 1}} for i in range(len(FOUND.get(q, [])))]


def _detail(eid: str) -> dict:
    _, q, i = eid.split("-")
    return {"meta": _meta(), "entity": {**_entity(q, int(i)), "description": None, "region": None, "parent": None}, "peers": [], "questions": [{
        "slug": f"sample-other-{q}-{i}", "text": FOUND[q][int(i)][3], "status": "active", "from_week": "2026-11-29", "to_week": WEEK,
        "inclusion_rate_4w": 0.2, "mean_rank": 3.0, "models": [{"model_id": m, "trials": 4, "mentions": 1, "mean_rank": 3.0, "cited": 0} for m in MODELS[:5]]}]}


def respond(path: str, q: dict) -> tuple[int, dict]:
    """(상태, 본문). path는 /api/v2 뒤쪽."""
    parts = path.strip("/").split("/")
    if path == "/runs":
        return 200, {"meta": _meta(), "runs": [
            {"id": f"run-{w}", "week_start": w, "scope": "national", "language": "ko", "trigger_type": "schedule", "status": s,
             "questions_total": 100, "questions_completed": 100, "started_at": f"{w}T00:00:00Z", "completed_at": f"{w}T09:00:00Z",
             "routes": {"batch": 0, "direct": 100, "openrouter": 0}}
            for w, s in (("2026-12-20", "completed"), ("2026-12-13", "completed"), ("2026-12-06", "completed"))]}
    if path == "/categories":
        rows = [_category(r[0]) for r in TREE]
        return 200, {"meta": _meta(), "total": len(rows), "categories": rows}
    if path == "/regions":
        return 200, {"meta": _meta(), "regions": _regions()}
    if path == "/entities/search":
        return 200, {"meta": _meta(), "entities": _search(q.get("q", ""))}
    if len(parts) == 2 and parts[0] == "entities":
        return 200, _detail(urllib.parse.unquote(parts[1]))
    if path == "/questions/results":
        slugs = [s for s in q.get("slugs", "").split(",") if s]
        return 200, {"meta": _meta(), "results": [_result(s) for s in slugs if s in QUESTIONS],
                     "missing": [s for s in slugs if s not in QUESTIONS], "unchanged": []}
    if len(parts) == 3 and parts[0] == "categories" and parts[2] == "questions":
        under = {r[0] for r in TREE if parts[1] in (r[0], r[2])}
        rows = [(s, t, k) for s, t, k in _questions() if k in under]
        limit, offset = int(q.get("limit", 100)), int(q.get("offset", 0))
        return 200, {"meta": _meta(), "category": _category(parts[1]), "priority": "", "total": len(rows), "questions": [
            {"id": f"q-{s}", "slug": s, "text": t, "intent": "best", "topic": k, "region_id": None, "status": "active", "retired_at": None,
             "replaced_by": None, "rank": {"score": 10, "search_component": 0, "estimate_component": 10, "basis": "estimate_only"},
             "first_measured_week": "2026-10-18", "weeks_measured": 10}
            for s, t, k in rows[offset : offset + limit]]}
    return 404, {"error": "No such route", "code": "NOT_FOUND"}


def transport(url: str, headers: dict, timeout: float) -> tuple[int, dict, bytes]:
    parsed = urllib.parse.urlparse(url)
    q = dict(urllib.parse.parse_qsl(parsed.query))
    status, body = respond(parsed.path.removeprefix("/api/v2"), q)
    head = {"Content-Type": "application/json", "X-RateLimit-Limit": "30", "X-RateLimit-Remaining": "29",
            "X-Quota-Limit": "1000", "X-Quota-Remaining": "900", "X-Quota-Month-Limit": "10000", "X-Quota-Month-Remaining": "9000"}
    return status, head, json.dumps(body, ensure_ascii=False).encode()
