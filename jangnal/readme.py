"""README의 '이번 주에 세어 보니'를 지금 데이터로 채운다. 견본 데이터일 때는 숫자를 적지 않는다."""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

from . import say

START, END = "<!-- 이번 주: build.py가 채운다 -->", "<!-- 이번 주 끝 -->"
DEPLOY_START, DEPLOY_END = "<!-- 배포 확인: tools/check_deploy.py가 연 결과 -->", "<!-- 배포 확인 끝 -->"
PHONE_START, PHONE_END = "<!-- 휴대폰: tools/measure_phone.py가 잰 값을 build.py가 채운다 -->", "<!-- 휴대폰 끝 -->"
GENRANK = "https://www.genrank.com/ko-kr"


def block(site, video_url: str = "") -> str:
    lines = []
    if site.base_url:
        lines.append(f"**써 보기** {site.base_url}")
    if video_url:
        lines.append(f"**시연 영상** {video_url}")
    lines = ["  \n".join(lines), ""] if lines else []
    if site.g["sample"]:
        return "\n".join([*lines, "> 지금 들어 있는 것은 **견본 데이터**입니다. `python fetch.py`로 실제 측정을 읽으면 이 자리에 이번 주에 센 결과가 적힙니다."])

    f, tell, pool, week = site.facts(), site.tell, site.g["pool"], site.g["week_start"]
    town = lambda t: f"[{tell.label(t)}]({site.base_url}town/{t}/)" if site.base_url else tell.label(t)  # noqa: E731
    many = lambda ids, n: ", ".join(town(t) for t in ids[:n]) + (f" 등 {len(ids)}곳" if len(ids) > n else "")  # noqa: E731
    name = lambda x: f"[{x['name']}]({site.base_url}e/{quote(x['slug'])}/)" if site.base_url else x["name"]  # noqa: E731
    names = ", ".join(tell.model_name[m["id"]] for m in tell.models)
    zero, when = len(f["zero"]), tell.week_word
    lines += [
        f"## {when}에 세어 보니 ({week} 주 측정)", "",
        f"AI {tell.ai}({names})에게 갈 곳을 물은 말 {pool['read']}가지, 답변 {say.comma(pool['answers'])}건에서 전국 시·군 {f['total']}곳의 이름을 셌습니다. 출처: [GenRank.com]({GENRANK})", "",
    ]
    if site.notice:
        lines += [f"> **{site.notice['head']}** {site.notice['body']}", ""]
    if zero:
        lines.append(f"- **{zero}곳은 {when}에 한 번도 안 불렸습니다(0번).** 그 가운데 {len(f['zero_with_market'])}곳에 5일장 {f['zero_markets']}곳이 섭니다: {many(f['zero_with_market'], 20)}")
    lines.append(f"- **AI가 5일장을 말한 답은 {say.comma(pool['answers'])}건 가운데 {f['talk']}건{'뿐' if f['talk_rare'] else ''}입니다.** 전국에 서는 5일장은 {f['markets']}곳입니다"
                 + "".join(f". 말한 것은 [“{q['text']}”]({GENRANK}/q/{q['slug']})에 답한 {who}" for q, who in f["talk_by"][:1]))
    if f["month"]:
        lines.append(f"- **그 {zero}곳 가운데 {len(f['month'])}곳은 4주 내내 0번입니다:** {many(f['month'], 12)}. 최근 4주 답변에서 뽑힌 이름 {say.comma(pool['recent_names'])}개에도 없습니다")
    for (word, n), ids in f["hills"]:
        tail = "은" if len(ids) > 3 or say.has_tail(tell.label(ids[-1])) else "는"
        lines.append(f"- **{say.josa(word, '은/는')} {n}번 불렸는데, 거기 걸친 {many(ids, 3)}{tail} 0번입니다.**")
    if f["old_zero"]:
        m = f["old_zero"][0]
        lines.append(f"- **문 연 지 100년 넘은 장 {f['old']}곳 가운데 {len(f['old_zero'])}곳이 그 {zero}곳에 있습니다.** 가장 오래된 곳은 {m['since']}년에 연 {site.market_name(site.towns[m['town']], m)}")
    if f["ways"]:
        lines.append(f"- **그 {zero}곳 가운데 {len(f['ways'])}곳은 말을 바꿔 물으면 나옵니다:** " + ", ".join(f"{town(t)}([“{e['ask']['text']}”]({GENRANK}/q/{e['ask']['slug']}))" for t, e in f["ways"]))
    lines.append(f"- **많이 불린 다섯 고을이 전체의 {f['top_share']}%를 가져갔습니다:** " + ", ".join(f"{town(t)} {n}번" for t, n in f["top"]))
    lines.append("- **늘 나오는 이름 옆에도 장이 섭니다:** " + ", ".join(f"{name(x['name'])} {x['name']['n']}번 → {town(x['id'])} {x['markets'][0]['name']} {x['date'].month}/{x['date'].day}" for x in site.famous(5)))

    sat = site.today + timedelta(days=(5 - site.today.weekday()) % 7)
    rows = [r for r in site.rows(sat) if r["quiet"]][:8]
    if rows:
        lines += ["", f"### {sat.month}월 {sat.day}일 토요일, {site.quiet_word_passive} 고을에 서는 장", "", "| 고을 | AI가 부른 횟수 | 장 | 한 줄 |", "|---|---|---|---|"]
        lines += [f"| {town(r['id'])} ({r['sido']}) | {r['called']}번 | {', '.join(m['name'] for m in r['markets'])} | {r['line']} |" for r in rows]
    lines += ["", "<details><summary>글에 옮겨 쓸 때 (그대로 복사)</summary>", "", "```text", plain(site), "```", "", "</details>"]
    small = lambda q: [(t, n) for t, n in q["towns"].items() if site.towns[t].kind != "도시"]  # noqa: E731
    asked = sorted((q for q in site.g["questions"] if small(q)), key=lambda q: -len(small(q)))[:4]
    if asked:
        lines += ["", "### 세는 데 쓴 질문 원문 (GenRank.com)", ""]
        for q in asked:
            top = ", ".join(f"{tell.label(t)} {n}" for t, n in small(q)[:5])
            lines.append(f"- [“{q['text']}”]({GENRANK}/q/{q['slug']}) → {top}")
    return "\n".join(lines)


def plain(site) -> str:
    """링크 없는 글. 소개 글이나 제출 칸에 그대로 붙인다."""
    f, tell, pool = site.facts(), site.tell, site.g["pool"]
    y, m, d = (int(x) for x in site.g["week_start"].split("-"))
    label, zero = tell.label, len(f["zero"])
    lines = [f"{y}년 {m}월 {d}일 주에 AI {tell.ai}의 답변 {say.comma(pool['answers'])}건(갈 곳을 묻는 말 {pool['read']}가지)에서 세어 보니"]
    if zero:
        lines.append(f"- 시·군 {f['total']}곳 가운데 {zero}곳은 이름이 한 번도 안 나왔습니다(0번). 그 가운데 {len(f['zero_with_market'])}곳에 5일장 {f['zero_markets']}곳이 섭니다.")
    lines.append(f"- AI가 5일장을 말한 답은 {f['talk']}건{'뿐' if f['talk_rare'] else ''}입니다. 전국에 서는 5일장은 {f['markets']}곳입니다.")
    if f["month"]:
        lines.append(f"- 그 {zero}곳 가운데 {len(f['month'])}곳은 4주 내내 0번입니다: " + ", ".join(label(t) for t in f["month"]) + ".")
    for (word, n), ids in f["hills"][:2]:
        names = ", ".join(label(t) for t in ids[:3])
        lines.append(f"- {say.josa(word, '은/는')} {n}번 불렸는데, 거기 걸친 {say.josa(names, '은/는')} 0번입니다.")
    if f["old_zero"]:
        lines.append(f"- 문 연 지 100년 넘은 장 {f['old']}곳 가운데 {len(f['old_zero'])}곳이 그 {zero}곳에 있습니다.")
    lines.append(f"- 많이 불린 다섯 고을이 전체의 {f['top_share']}%를 가져갔습니다: " + ", ".join(f"{label(t)} {n}번" for t, n in f["top"]) + ".")
    lines.append("출처: GenRank.com (공개된 답변 원문을 이 작품이 직접 셈) · 장날: 공공데이터포털")
    return "\n".join(lines)


def phone(p: dict) -> str:
    """가로 360px 첫 화면의 그림과 잰 값."""
    if not p["rows"]:
        return "`python tools/measure_phone.py`를 돌리면 여기에 잰 값이 적힙니다."
    a, b = p["markets"]
    lines = [
        f'<img src="static/look/phone-360.png" width="{p["image"][0] // 2}" alt="가로 {p["width"]}px 첫 화면과 잰 값. {p["town"]}, {a}, {b}, 이 장 보러 가기 단추가 모두 보인다">', "",
        f"{p['date_text']}, {p['town']}. 이날은 {say.josa(a, '과/와')} {b}, 두 곳이 서서 장 이름이 두 줄입니다. 아래는 가로 {p['width']}px, 세로 {p['fold']}px 화면을 실제 브라우저로 열어 잰 값입니다({p['measured']}).", "",
        "| 읽는 차례 | 화면에 적힌 글 | 글자 크기 | 위에서 | 다음까지 여백 |", "|---|---|---|---|---|",
    ]
    lines += [f"| {i}. {r['what']} | {r['says']} | {r['size']}px | {r['top']}~{r['bottom']}px | {'화면 끝까지 ' if i == len(p['rows']) else ''}{r['gap']}px |" for i, r in enumerate(p["rows"], 1)]
    lines += ["", f"좌우 여백은 종이 바깥 {p['outside']}px, 안쪽 {p['inside']}px입니다. 단추가 {p['button_bottom']}px에서 끝나 화면을 밀어 올리지 않고 누를 수 있습니다. "
                  f"화순만 맞춘 것이 아닙니다. 미리 만들어 둔 {p['days']}일 치를 모두 열어 보니 가장 낮은 날도 {p['worst']}px에서 끝났고, 전국 5일장 이름 {p['names']}개를 모두 넣어 보니 가장 긴 {p['longest']}까지 한 줄에 들어갔습니다."]
    return "\n".join(lines)


def deploy(d: dict) -> str:
    """배포한 주소를 연 결과."""
    if not d:
        return "`python tools/check_deploy.py <배포한 주소>`를 돌리면 연 결과가 여기에 적힙니다."
    when = d["at"][:16].replace("T", " ")
    lines = [f"**{when}에 {d['url']} 을 연 결과**", "", "| 쪽 | 주소 | HTTP |", "|---|---|---|"]
    lines += [f"| {p['kind']} | {d['url']}{quote(p['path'])} | {p['status'] or '열리지 않음'} |" for p in d["pages"]]
    lines += ["", f"robots.txt: {d['robots']}. sitemap.xml: {say.comma(d['sitemap'])}쪽."]
    lines += [f"- 고칠 것: {w}" for w in d["wrong"]] or ["noindex 없음, robots.txt 차단 없음, canonical 일치, 첫 HTML에 내용 있음."]
    return "\n".join(lines)


def refresh(site, path: Path, video_url: str = "") -> None:
    text = path.read_text(encoding="utf-8")
    new = text
    for start, end, body in ((START, END, block(site, video_url)), (PHONE_START, PHONE_END, phone(site.phone)), (DEPLOY_START, DEPLOY_END, deploy(site.deploy))):
        new = re.sub(re.escape(start) + ".*?" + re.escape(end), lambda m: f"{start}\n{body}\n{end}", new, count=1, flags=re.S)
    if new != text:
        path.write_text(new, encoding="utf-8", newline="\n")

