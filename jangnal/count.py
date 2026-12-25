"""답변 원문에서 고을이 불린 횟수를 센다.

세는 단위는 답변 한 건이다. 한 답변에 이름이 다섯 번 나와도 1번.
원문은 data/에 남기지 않는다. 센 숫자와, 근거로 보일 짧은 인용만 남긴다.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from .goeul import Finder, quote
from .pick import safe

SLIM = 2  # slim()이 남기는 모양의 판. 바뀌면 예전에 저장해 둔 답변은 다시 읽는다
EVIDENCE = 4  # 고을마다 남길 인용 수
MARKET_DAY = re.compile(r"(?<!\d)(?:오일|5일)(?:장(?![소기마치])|시장)|닷새장")  # AI가 5일장을 입에 올렸나


def _text(response: dict) -> str:
    return response.get("response_text") or ""


def slim(result: dict) -> dict:
    """받은 응답에서 세는 데 쓰는 것만. .cache/에만 두고 저장소에는 올리지 않는다."""
    q = result.get("question") or {}
    cells = result.get("cells_4w") or {}
    return {
        "v": SLIM,
        "slug": q.get("slug"),
        "text": q.get("text"),
        "categories": [c for c in q.get("categories") or [] if isinstance(c, str)],
        "week_start": result.get("week_start"),
        "methodology_version": result.get("methodology_version"),
        "models": [{"id": m.get("model_id"), "name": m.get("name")} for m in result.get("models") or []],
        "responses": [
            {
                "model_id": r.get("model_id"),
                "status": r.get("status"),
                "week_start": r.get("week_start"),
                "response_text": r.get("response_text"),
                "entities": [{"slug": e.get("slug"), "name": e.get("name")} for e in r.get("entities") or []],
            }
            for r in result.get("responses") or []
        ],
        "cells": [
            {"entity_id": c.get("entity_id"), "mentions": c.get("mentions") or 0, "trials": c.get("trials") or 0}
            for c in cells.get("cells") or []
        ],
        "cell_names": {e.get("id"): e.get("name") for e in result.get("entities") or []},  # 4주 칸에는 id만 있고, 이름은 결과 바깥쪽 목록에 있다
    }


def _bare(name: str) -> str:
    return re.sub(r"\s*\(.*?\)|[\s·]", "", name)


def places(name: str, finder: Finder) -> tuple[list[str], bool]:
    """이름이 어느 고을에 있나. (고을들, 여러 고을에 걸친 이름인가)

    그 고을에만 있는 명소로 잡혔으면 그쪽이 맞다. '서울랜드'는 서울이 아니라 과천, '안양CC'는 군포.
    '강릉'처럼 고을 이름 그 자체는 고을 화면이 있으니 빈 목록을 준다."""
    if "➔" in name or "→" in name:  # 이름이 아니라 걷는 차례를 적은 것
        return [], False
    bare = _bare(name)
    if any(re.fullmatch(re.escape(t.name) + "(?:특별자치도|특별자치시|광역시|특별시|시|군|도)?(?:여행|지역)?", bare) for t in finder.towns.values()):
        return [], False
    hits = finder.find(name)[0]
    marked = [t for t, h in hits.items() if h.marks]
    named = [t for t, h in hits.items() if h.by_name]
    if marked or named:
        return sorted(marked or [t for t in named if finder.towns[t].kind != "도시"] or named), False
    return sorted(t for t, h in hits.items() if h.shared & set(finder.towns[t].shared)), True


def count(results: list[dict], finder: Finder, level: dict[str, int]) -> dict:
    """results: slim()을 거친 응답들. level: 분류 key → 깊이. 질문은 가장 깊은 분류에 넣는다."""
    towns = finder.towns
    blank = {t: {"called": 0, "by_name": 0, "by_mark": 0, "recent_4w": 0, "vague": 0} for t in towns}
    by_model = {t: Counter() for t in towns}
    marks = {t: Counter() for t in towns}
    shared = {t: Counter() for t in towns}
    asked_in = {t: set() for t in towns}
    entity_name: dict[str, str] = {}
    entity_in: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))  # GenRank.com이 뽑은 이름 → 질문 → 부른 AI
    word_in: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))    # 우리가 찾은 명소 → 질문 → 부른 AI
    evidence = defaultdict(list)

    weeks = Counter(r["week_start"] for r in results if r.get("week_start"))
    week = max(weeks, key=lambda w: (weeks[w], w)) if weeks else None
    versions = Counter(r["methodology_version"] for r in results if r.get("methodology_version"))
    model_name: dict[str, str] = {}
    recent_names: set[str] = set()
    models: set[str] = set()  # 이번 주에 답을 한 번이라도 낸 AI
    pool = Counter()
    questions, market_talk = [], []

    for r in results:
        if r.get("week_start") != week:
            pool["other_week"] += 1
            continue
        for m in r["models"]:
            if m["id"] and m["name"]:
                model_name[m["id"]] = m["name"]
        named_here = Counter()
        answered: set[str] = set()
        for a in r["responses"]:
            mid = a["model_id"]
            if a["status"] != "ok" or not mid or not _text(a).strip():
                pool["no_answer"] += 1
                continue
            if mid in answered or a["week_start"] not in (None, week):  # 한 질문에 AI마다 이번 주 답 하나씩
                continue
            answered.add(mid)
            models.add(mid)
            hits, tidy = finder.find(_text(a))
            local = False
            for tid, h in hits.items():
                for w in h.marks | h.shared:
                    word_in[_bare(w)][r["slug"]].add(mid)
                for w in h.shared:
                    shared[tid][w] += 1
                if not h.called:
                    blank[tid]["vague"] += h.maybe
                    continue
                local = local or towns[tid].kind != "도시"
                blank[tid]["called"] += 1
                blank[tid]["by_name" if h.by_name else "by_mark"] += 1
                by_model[tid][mid] += 1
                asked_in[tid].add(r["slug"])
                named_here[tid] += 1
                for w in h.marks:
                    marks[tid][w] += 1
                if len(evidence[tid]) < 40:
                    evidence[tid].append({"q": r["slug"], "m": mid, "s": quote(tidy, h.pos)})
            pool["answers"] += 1
            pool["answers_with_town"] += local
            talk = MARKET_DAY.search(tidy)
            if talk:
                market_talk.append({"q": r["slug"], "m": mid, "s": quote(tidy, talk.start())})
            for slug, name in dict.fromkeys((e["slug"], e["name"]) for e in a["entities"]):
                if safe(slug) and name:
                    entity_name[slug] = name
                    entity_in[slug][r["slug"]].add(mid)
        # 최근 4주 이름 목록: 이번 주 원문에 없어도 앞선 주에 나왔는지 본다
        for c in r["cells"]:
            name = r["cell_names"].get(c["entity_id"])
            if name and c["mentions"]:
                recent_names.add(name)
                for tid, h in finder.find(name)[0].items():
                    if h.called:
                        blank[tid]["recent_4w"] += c["mentions"]
        questions.append({
            "slug": r["slug"],
            "text": r["text"],
            "category": max((c for c in r["categories"] if c in level), key=lambda c: (level[c], c), default=None),
            "answers": len(answered),
            "towns": dict(sorted(named_here.items(), key=lambda x: (-x[1], x[0]))),
        })

    order = sorted(models)
    out = {}
    for tid in towns:
        s = blank[tid]
        out[tid] = {
            **s,
            "questions": len(asked_in[tid]),
            "by_model": {m: by_model[tid][m] for m in order},
            "marks": dict(marks[tid].most_common(5)),
            "shared": dict(shared[tid].most_common(4)),
            "evidence": _spread(evidence[tid]),
            "elsewhere": [],
        }
    names = []
    for slug, asked in entity_in.items():
        where, spread = places(entity_name[slug], finder)
        # 덕유산처럼 우리도 찾는 이름이면 글에 적힌 답까지 더한다. 그래야 다른 화면의 '덕유산은 16번'과 숫자가 맞는다
        for q, who in word_in.get(_bare(entity_name[slug]), {}).items():
            asked[q] = asked.get(q, set()) | who
        if where:
            names.append({"slug": slug, "name": entity_name[slug], "n": sum(map(len, asked.values())), "towns": where, "spread": spread,
                          "asked": {q: sorted(who) for q, who in sorted(asked.items(), key=lambda x: (-len(x[1]), x[0]))}})
    names.sort(key=lambda x: (-x["n"], x["slug"]))
    questions.sort(key=lambda q: q["slug"])
    return {
        "week_start": week,
        "methodology_version": versions.most_common(1)[0][0] if versions else None,
        "models": [{"id": m, "name": model_name.get(m, m)} for m in order],
        "pool": {
            "read": len(questions),
            "answers": pool["answers"],
            "answers_with_town": pool["answers_with_town"],
            "no_answer": pool["no_answer"],
            "other_week": pool["other_week"],
            "recent_names": len(recent_names),
            "market_talk": len(market_talk),
        },
        "market_talk": market_talk[:8],
        "questions": questions,
        "towns": out,
        "names": names,
    }


def _spread(found: list[dict]) -> list[dict]:
    """인용은 되도록 다른 AI, 다른 질문에서 하나씩."""
    out, models, slugs = [], set(), set()
    for strict in (True, False):
        for e in found:
            if len(out) >= EVIDENCE:
                return out
            if e in out or (strict and (e["m"] in models or e["q"] in slugs)):
                continue
            out.append(e)
            models.add(e["m"])
            slugs.add(e["q"])
    return out
