"""GenRank.com API v2에서 이번 주 답변을 읽어 고을이 불린 횟수를 세고, 사이트를 다시 만든다.

    GENRANK_API_KEY=... python fetch.py     실제 데이터
    python fetch.py --recount               읽어 둔 답변을 다시 세기 (규칙표를 고쳤을 때. 키가 필요 없다)
    python fetch.py --sample                키 없이 견본 데이터 (모든 화면에 견본 띠가 붙는다)

키는 환경변수에서만 읽는다. 실패하면 지금 있는 data/genrank.json을 그대로 둔다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from jangnal.api import ApiError, GenRank, QuotaExceeded
from jangnal.count import SLIM, count, slim
from jangnal.dates import KST
from jangnal.goeul import SIDO, Finder, load
from jangnal.pick import Picker, is_place, is_trip_category, roots, safe

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "genrank.json"
HISTORY = ROOT / "data" / "history.json"
STATUS = ROOT / "data" / "status.json"  # 마지막으로 물어본 결과. 화면이 '셀 답변이 없는 주'나 '못 읽음'을 알려 주는 데 쓴다
CACHE = ROOT / ".cache"

EDITION = 2            # 고르고 세는 법의 판. 바뀌면 같은 주라도 다시 읽는다
MOST_QUESTIONS = 420   # 한 번에 읽을 질문. 등록 계정 하루 한도(1,000)의 절반 아래
BUNDLE = 25            # /questions/results 한 번에 묶을 수 (문서상 최대 50)
KEEP_BACK = 8          # 한도에서 남겨 둘 몫
GIVE_UP = 3            # 연달아 이만큼 못 읽으면 멈춘다
MOST_SEARCH = 60       # 안 불린 고을을 이름으로 찾아볼 수
MOST_LOOK = 30         # 찾은 이름이 어떤 질문에서 불렸는지 들여다볼 수
SEARCH_SECONDS = 150   # 찾아보기에 쓰는 시간
FEWEST_ANSWERS = 60    # 이보다 적게 읽었으면 데이터를 바꾸지 않는다


class EmptyWeek(Exception):
    """측정은 끝났는데 셀 답변이 한 건도 없는 주."""

    def __init__(self, week: str, asked: int):
        super().__init__(f"{week} 주에는 셀 답변이 없습니다 (질문 {asked}개)")
        self.week, self.asked = week, asked


class TooFew(ApiError):
    """답변이 너무 적어 '안 불렸다'고 말할 수 없는 주."""

    def __init__(self, week: str, answers: int):
        super().__init__(f"답변을 {answers}건밖에 못 읽어 데이터를 바꾸지 않습니다")
        self.week, self.answers = week, answers


def say(text: str) -> None:
    print(text, flush=True)


def save(path: Path, data) -> None:
    """임시 파일에 다 쓴 뒤 바꿔치기. 중간에 끊겨도 예전 파일이 남는다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    tmp.replace(path)


def read(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def stored(week: str) -> dict:
    """그 주에 읽어 둔 답변. 예전 모양으로 남긴 것은 없는 셈 친다."""
    return {k: v for k, v in (read(CACHE / f"{week}.json", {}) or {}).items() if v.get("v") == SLIM}


def note(result: str, **more) -> None:
    """화면에 알릴 상태. 오류 문장은 그대로 옮기지 않고 종류만 적는다.

    ok 읽었거나 새 측정이 없음 / none 셀 답변이 한 건도 없는 주 / few 답변이 너무 적음 / quota 한도를 다 씀 / key 키가 안 맞음 / busy 응답이 없거나 깨짐"""
    save(STATUS, {"result": result, "at": datetime.now(KST).isoformat(timespec="minutes"), **more})


def kind(e: ApiError) -> dict:
    if isinstance(e, TooFew):
        return {"result": "few", "week": e.week, "answers": e.answers}
    return {"result": "quota" if isinstance(e, QuotaExceeded) else "key" if e.status in (401, 403) else "busy"}


# ── 단계 ──

def finished_week(api: GenRank) -> str:
    """끝난 측정 가운데 가장 최근 주."""
    runs = api.get("/runs", weeks=4).get("runs") or []
    done = [r["week_start"] for r in runs
            if r.get("status") == "completed" and r.get("week_start") and r.get("scope", "national") == "national"]
    if not done:
        raise ApiError("끝난 측정 주가 없습니다")
    return max(done)


def list_questions(api: GenRank, categories: list[dict], want: int) -> tuple[list, int]:
    """갈 곳과 관련된 분류의 질문 목록. 충분히 모이면 다음 분류는 부르지 않는다."""
    listed, seen_total = [], 0
    picker = Picker(Finder())
    for root in roots(categories):
        offset = 0
        while True:
            page = api.get(f"/categories/{root['key']}/questions", limit=200, offset=offset)
            questions = page.get("questions") or []
            listed += [(q, root["key"], is_place(root)) for q in questions]
            offset += len(questions)
            if not questions or offset >= (page.get("total") or 0):
                break
        seen_total += offset
        good = len(picker.choose(listed, 10**6))
        say(f"  {root.get('name_ko')}: 질문 {offset}개를 훑음 → 갈 곳을 묻는 질문 모두 {good}개")
        if good >= want:
            break
    return listed, seen_total


def read_answers(api: GenRank, slugs: list[str], store: Path | None) -> tuple[list[dict], list[str]]:
    """답변 원문을 묶어서 읽는다. 같은 주에 읽어 둔 것은 다시 부르지 않는다."""
    have = stored(store.stem) if store else {}  # 파일 이름이 측정 주
    todo = [s for s in slugs if s not in have]
    if len(todo) < len(slugs):
        say(f"  {len(slugs) - len(todo)}개는 이미 읽어 둔 것을 씁니다")
    trouble, at, size, failed = [], 0, BUNDLE, 0
    while at < len(todo):
        part, left = todo[at : at + size], api.left()
        if left is not None and left - KEEP_BACK < len(part):
            part = part[: max(0, left - KEEP_BACK)]
            trouble.append("한도에 가까워 여기까지만 읽었습니다")
        if not part:
            break
        try:
            got = api.get("/questions/results", slugs=",".join(part)).get("results") or []
        except QuotaExceeded as e:
            trouble.append(str(e))
            break
        except ApiError as e:
            if e.status in (401, 403):
                raise
            failed += 1
            if failed == GIVE_UP:
                trouble.append(f"질문 {len(todo) - at}개는 못 읽었습니다: {e}")
                break
            size = max(5, size // 2)  # 한꺼번에 많이 물어 늦는 것일 수 있어 묶음을 반으로 줄인다
            continue
        at, failed = at + len(part), 0
        for r in got:
            s = slim(r)
            if s["slug"]:
                have[s["slug"]] = s
        if store:
            save(store, {k: v for k, v in have.items() if v["week_start"] == store.stem})
        say(f"  답변 읽기 {at}/{len(todo)} (오늘 남은 한도 {api.left() if api.left() is not None else '모름'})")
        if trouble:
            break
    return [have[s] for s in slugs if s in have], trouble


def look_elsewhere(api: GenRank, counted: dict, finder: Finder, names: dict[str, str], room: int) -> int:
    """안 불린 고을을 이름으로 찾아, 다른 질문에서는 불렸는지와 그 질문이 무엇인지 적어 둔다."""
    picker, read_now = Picker(finder), {q["slug"] for q in counted["questions"]}
    silent = [t for t, s in counted["towns"].items() if s["called"] == 0 and finder.towns[t].kind != "도시"]
    calls, start, found = 0, time.monotonic(), []

    def ask(path: str, **params) -> dict | None:
        nonlocal calls
        if calls >= room or time.monotonic() - start > SEARCH_SECONDS:
            return None
        calls += 1
        try:
            return api.get(path, **params)
        except ApiError:
            return None

    searched = 0
    for tid in silent[:MOST_SEARCH]:
        town = finder.towns[tid]
        got = ask("/entities/search", q=town.full if town.only else town.name, limit=20)
        if got is None:
            break
        searched += 1
        for e in got.get("entities") or []:
            if e.get("region_id") or not safe(e.get("slug")) or not safe(e.get("id")) or (e.get("match") or {}).get("kind") not in ("exact", "name", "alias"):
                continue
            hits = finder.find(e.get("name") or "")[0]
            n = (e.get("score_summary") or {}).get("mentions_4w") or 0
            trips = [c for c in e.get("categories") or [] if is_trip_category(c.get("key"))]
            if not n or not trips or tid not in hits or not hits[tid].by_name:
                continue
            c = max(trips, key=lambda c: c.get("level") or 0)
            found.append((tid, e["id"], {
                "slug": e["slug"], "name": e["name"], "category": c.get("name_ko") or names.get(c["key"], ""), "category_key": c["key"], "mentions_4w": n, "asked": []}))

    found.sort(key=lambda x: -x[2]["mentions_4w"])
    for _, eid, e in found[:MOST_LOOK]:
        got = ask(f"/entities/{quote(eid)}")
        if got is None:
            break
        for q in got.get("questions") or []:
            n = sum(m.get("mentions") or 0 for m in q.get("models") or [])
            if n and q.get("text") and safe(q.get("slug")) and q["slug"] not in read_now:
                e["asked"].append({"slug": q["slug"], "text": q["text"], "n": n, "pinned": picker.pinned(q["text"])})
        e["asked"] = sorted(e["asked"], key=lambda q: (q["pinned"], -q["n"]))[:3]
    for tid, _, e in found:
        mine = counted["towns"][tid]["elsewhere"]
        if len(mine) < 3:
            mine.append(e)
    return searched


def region_links(api: GenRank, finder: Finder) -> dict[str, dict]:
    """고을 → GenRank.com 지역 페이지. 공개된 업종이 하나라도 있는 곳만."""
    out = {}
    regions = api.get("/regions").get("regions") or []
    parents = {r.get("id"): r for r in regions}
    for r in regions:
        if not any(leaf.get("published") for leaf in r.get("leaves") or []):
            continue
        name, parent = (r.get("name_ko") or "").strip(), parents.get(r.get("parent_id")) or {}
        where = f"{parent.get('name_ko') or ''} {name}".strip()
        for t in finder.towns.values():
            if t.kind == "도시":
                same = r.get("level") == "sido" and name.startswith(t.name)
            else:  # 고성·광주처럼 이름이 둘인 곳은 시도까지 맞아야 한다
                same = name.split(" ")[-1] in (t.full, t.name) and (len(finder.by_name[t.name]) == 1 or re.match(SIDO[t.sido], where))
            if same and safe(r.get("slug")):
                out.setdefault(t.id, {"slug": r["slug"], "name": name})
    return out


def remember(data: dict) -> None:
    """주마다 고을별 횟수를 쌓아 둔다. 다음 주에 '처음 불린 고을'을 찾는 데 쓴다."""
    past = read(HISTORY, {}) or {}
    weeks = {} if past.get("sample", data["sample"]) != data["sample"] else past.get("weeks", {})
    weeks[data["week_start"]] = {
        "read": data["pool"]["read"],
        "answers_with_town": data["pool"]["answers_with_town"],
        "called": {t: s["called"] for t, s in data["towns"].items() if s["called"]},
    }
    save(HISTORY, {"sample": data["sample"], "weeks": dict(sorted(weeks.items())[-26:])})


def collect(api: GenRank, sample: bool) -> dict:
    finder = Finder()
    say("1. 끝난 측정 주 확인")
    week = finished_week(api)
    say(f"  {week} 주 측정")

    say("2. 분류와 지역 읽기")
    categories = api.get("/categories", limit=1000).get("categories") or []
    names = {c["key"]: c.get("name_ko") or c["key"] for c in categories}
    level = {c["key"]: c.get("level") or 0 for c in categories if safe(c["key"])}
    try:
        regions = region_links(api, finder)
    except QuotaExceeded:
        raise
    except ApiError as e:
        say(f"  지역 목록은 건너뜁니다: {e}")
        regions = {}

    store, left = None if sample else CACHE / f"{week}.json", api.left()
    budget = MOST_QUESTIONS if left is None else min(MOST_QUESTIONS, max(0, int((left - KEEP_BACK) * 0.85)))
    budget = max(budget, len(stored(week)) if store else 0)  # 읽어 둔 답변은 한도와 상관없이 쓴다
    say(f"3. 갈 곳을 묻는 질문 고르기 (이번에 읽을 수 있는 수 {budget})")
    listed, seen = list_questions(api, categories, budget)
    chosen = Picker(finder).choose(listed, budget)
    say(f"  {len(chosen)}개를 고름")

    say("4. 답변 원문 읽고 세기")
    results, trouble = read_answers(api, [q["slug"] for q, _ in chosen], store)
    counted = count(results, finder, level)
    counted["week_start"] = counted["week_start"] or week
    if not counted["pool"]["answers"] and not trouble:
        raise EmptyWeek(week, len(chosen))
    if counted["pool"]["answers"] < FEWEST_ANSWERS:
        raise TooFew(week, counted["pool"]["answers"])
    say(f"  답변 {counted['pool']['answers']}건, 최근 4주 이름 {counted['pool']['recent_names']}개")

    left = api.left()
    say("5. 안 불린 고을이 다른 질문에서는 불렸는지 찾아보기")
    searched = look_elsewhere(api, counted, finder, names, MOST_SEARCH + MOST_LOOK if left is None else left - KEEP_BACK)
    say(f"  {searched}곳을 찾아봄")

    return {
        "sample": sample,
        "edition": EDITION,
        "source": "GenRank.com",
        "source_url": "https://www.genrank.com",
        "fetched_at": datetime.now(KST).isoformat(timespec="seconds"),
        **counted,
        "pool": {"listed": seen, "chosen": len(chosen), **counted["pool"], "searched": searched},
        "categories": used_categories(counted, names),
        "regions": regions,
        "api": {
            "base": "https://www.genrank.com/api/v2",
            "calls": api.total_calls,
            "by_path": dict(sorted(api.calls.items())),
            "waits": api.waits,
            "stale_answers": api.stale,
            "per_minute_limit": api.per_minute,
            "trouble": trouble,
        },
    }


def used_categories(counted: dict, names: dict[str, str]) -> list[dict]:
    return [{"key": k, "name": names.get(k, k)} for k in sorted({q["category"] for q in counted["questions"] if q["category"]})]


def recount(old: dict) -> dict:
    """읽어 둔 답변을 지금 규칙으로 다시 고르고 센다. 키도 네트워크도 쓰지 않는다."""
    finder, was = Finder(), {q["slug"]: q["category"] for q in old["questions"]}
    picker = Picker(finder)
    results = [r for r in (read(CACHE / f"{old['week_start']}.json", {}) or {}).values()
               if picker.score(r, any(c.startswith("places") for c in r["categories"])) is not None]
    counted = count(results, finder, {c: c.count("-") for r in results for c in r["categories"]})
    for q in counted["questions"]:
        q["category"] = was.get(q["slug"], q["category"])
    for tid, s in counted["towns"].items():
        if not s["called"]:
            s["elsewhere"] = [{"asked": [], **e} for e in old["towns"][tid]["elsewhere"] if is_trip_category(e["category_key"]) and e["mentions_4w"]]
    return {**old, **counted, "pool": {**old["pool"], **counted["pool"], "chosen": len(results)},
            "categories": used_categories(counted, {c["key"]: c["name"] for c in old["categories"]})}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", action="store_true", help="키 없이 견본 데이터를 만든다")
    ap.add_argument("--force", action="store_true", help="이미 읽은 주라도 다시 센다")
    ap.add_argument("--recount", action="store_true", help="읽어 둔 답변을 키 없이 다시 센다")
    ap.add_argument("--no-build", action="store_true", help="사이트는 만들지 않는다")
    args = ap.parse_args()
    old = read(DATA, {}) or {}

    if args.recount:
        if old.get("sample") is not False or not (CACHE / f"{old['week_start']}.json").exists():
            say("다시 셀 답변이 없습니다. 먼저 python fetch.py로 읽어 오세요")
            return 2
        return keep(recount(old), not args.no_build)

    if args.sample:
        from tools.mock_api import transport

        api = GenRank("sample", transport=transport, sleep=lambda s: None)
    else:
        key = os.environ.get("GENRANK_API_KEY", "").strip()
        if not key:
            say("환경변수 GENRANK_API_KEY가 없습니다. 키 없이 보려면: python fetch.py --sample")
            return 2
        api = GenRank(key)

    try:
        if not args.sample and not args.force and old.get("sample") is False:
            week = finished_week(api)
            if old.get("week_start") == week and old.get("edition") == EDITION:
                say(f"{week} 주는 이미 읽었습니다. 새 측정이 나오면 다시 읽습니다. 사이트만 다시 만듭니다")
                note("ok")
                return 0 if args.no_build else rebuild()
        data = collect(api, args.sample)
        if old.get("sample") is False and old["week_start"] == data["week_start"] and data["pool"]["answers"] < old["pool"]["answers"] and data["api"]["trouble"]:
            raise ApiError(f"같은 주를 다시 읽다가 끊겨 {data['pool']['answers']}건뿐입니다")
    except EmptyWeek as e:
        say(f"{e}. 지금 있는 데이터는 그대로 두고, 첫 화면에 그렇다고 적습니다")
        if not old:
            return 1
        note("none", week=e.week, asked=e.asked)
        return 0 if args.no_build else rebuild()
    except ApiError as e:
        say(f"멈춤: {e}")
        say("지금 있는 데이터는 그대로 두었습니다" if old else "아직 데이터 파일이 없습니다")
        note(**kind(e))
        return 1

    return keep(data, not args.no_build)


def keep(data: dict, build_too: bool) -> int:
    save(DATA, data)
    remember(data)
    note("ok")
    zero = [data["towns"][t.id] for t in load().values() if t.kind != "도시" and not data["towns"][t.id]["called"]]
    say(f"저장: 답변 {data['pool']['answers']}건, 이번 주 0번인 시·군 {len(zero)}곳(그 가운데 4주 내내 {sum(not s['recent_4w'] for s in zero)}곳), "
        f"명소·브랜드 {len(data['names'])}개, API 호출 {data['api']['calls']}번")
    return rebuild() if build_too else 0


def rebuild() -> int:
    from build import build

    say("6. 사이트 만들기")
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main())
