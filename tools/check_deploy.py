"""배포한 주소를 검색엔진처럼 열어 본다.

    python tools/check_deploy.py https://아이디.github.io/저장소/
    python tools/check_deploy.py                                    site.config.json에 적힌 주소로

보는 것: 종류마다 한 쪽씩 로그인 없이 HTTP 200인지, 자바스크립트를 돌리기 전 HTML에 내용이 들어 있는지,
noindex(메타 태그와 X-Robots-Tag)가 없는지, robots.txt가 검색엔진을 막지 않는지, canonical이 그 주소와 같은지, sitemap.xml에 실렸는지.
결과는 data/deploy.json과 README의 '배포와 검색엔진'에 남는다.
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from html import unescape
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from build import config  # noqa: E402
from jangnal import readme  # noqa: E402
from jangnal.dates import KST, today  # noqa: E402
from jangnal.site import Site  # noqa: E402

BOTS = ["Googlebot", "Yeti", "Bingbot", "Daum"]  # 구글, 네이버, 빙, 다음
AGENT = "jangnal-check-deploy/1.0"


class Stay(urllib.request.HTTPRedirectHandler):
    """로그인 화면으로 넘기는 주소를 200으로 착각하지 않게, 넘어가지 않고 그대로 본다."""

    def redirect_request(self, *a):
        return None


def get(url: str, tries: int = 1) -> tuple[int, dict, str]:
    """(상태, 머리글, 본문). 막 배포한 주소는 잠깐 404일 수 있어 몇 번 다시 연다."""
    for i in range(tries):
        try:
            with urllib.request.build_opener(Stay).open(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=20) as r:
                return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            status, head = e.code, {k.lower(): v for k, v in e.headers.items()}
        except (urllib.error.URLError, OSError) as e:
            status, head = 0, {"error": str(e)}
        if i + 1 < tries:
            time.sleep(10)
    return status, head, ""


def pages(data: dict, markets: list[dict]) -> list[tuple[str, str, str]]:
    """종류마다 한 쪽: (이름, 경로, 첫 HTML에 들어 있어야 하는 말)"""
    silent = [t for t in dict.fromkeys(m["town"] for m in markets if m["days"]) if not data["towns"][t]["called"]]
    town = (silent or [m["town"] for m in markets if m["days"]])[0]
    fair = next(m for m in markets if m["town"] == town and m["days"])
    name, asked = data["names"][0], data["questions"][0]
    return [
        ("홈", "", "이 장 보러 가기"), ("날짜", f"day/{today()}/", "이 장 보러 가기"), ("고을", f"town/{town}/", "둘이 이 장날 가기"), ("약속장", f"meet/{fair['id']}/", fair["address"]),
        ("이름", f"e/{name['slug']}/", name["name"]), ("질문", f"q/{asked['slug']}/", asked["text"]), ("분류", f"c/{data['categories'][0]['key']}/", data["categories"][0]["name"]),
        ("안 불린 고을", "unnamed/", "세어 보니"), ("세는 법", "method/", "이렇게 셌습니다"),
    ]


def look(base: str, tries: int = 1) -> dict:
    data = json.loads((ROOT / "data" / "genrank.json").read_text(encoding="utf-8"))
    markets = json.loads((ROOT / "data" / "markets.json").read_text(encoding="utf-8"))["markets"]
    base = base.rstrip("/") + "/"
    host = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    out = {"url": base, "at": datetime.now(KST).isoformat(timespec="minutes"), "pages": [], "wrong": []}
    wrong = out["wrong"].append

    # robots.txt는 도메인 맨 위의 것만 효력이 있다. 저장소 이름이 붙는 주소(아이디.github.io/저장소/)라면 아이디.github.io/robots.txt
    status, _, text = get(f"{host}/robots.txt")
    rules = RobotFileParser()
    rules.parse(text.splitlines() if status == 200 else [])
    out["robots"] = f"{host}/robots.txt " + ("읽음" if status == 200 else f"없음({status}), 막지 않음")

    for i, (kind, path, words) in enumerate(pages(data, markets)):
        url = base + quote(path)
        status, head, html = get(url, tries if i == 0 else min(tries, 4))
        body = unescape(re.sub(r"<script.*?</script>", " ", html, flags=re.S))
        out["pages"].append({"kind": kind, "path": path, "status": status})
        if status != 200:
            wrong(f"{kind} {url}: HTTP {status or head.get('error')}{' → ' + head['location'] if 'location' in head else ''}")
            continue
        if words not in body:
            wrong(f"{kind} {url}: 첫 HTML에 '{words}'가 없습니다")
        if re.search(r"<meta[^>]+name=[\"']?(?:robots|googlebot)[\"']?[^>]*noindex", html, re.I) or "noindex" in head.get("x-robots-tag", "").lower():
            wrong(f"{kind} {url}: noindex가 붙어 있습니다")
        blocked = [b for b in BOTS if not rules.can_fetch(b, url)]
        if blocked:
            wrong(f"{kind} {url}: robots.txt가 {', '.join(blocked)}을 막습니다")
        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        if not canonical or unquote(unescape(canonical.group(1))) != unquote(url):
            wrong(f"{kind} {url}: canonical이 {canonical.group(1) if canonical else '없습니다'}. python build.py --url {base} 로 다시 만드세요")
        if kind == "홈":
            image = re.search(r'<meta property="og:image" content="([^"]+)"', html)
            if not image or get(unescape(image.group(1)))[0] != 200:
                wrong("공유 그림이 열리지 않습니다")

    status, _, text = get(base + "sitemap.xml")
    listed = {unquote(unescape(u)) for u in re.findall(r"<loc>([^<]+)</loc>", text)}
    out["sitemap"] = len(listed)
    if status != 200 or not listed:
        wrong(f"{base}sitemap.xml: HTTP {status}")
    lost = [p["path"] for p in out["pages"] if p["status"] == 200 and base + p["path"] not in listed]
    if listed and lost:
        wrong(f"sitemap.xml에 없는 쪽: {', '.join(lost[:3])}")
    return out


def main() -> int:
    c = config()
    url = next((a for a in sys.argv[1:] if a.startswith("http")), "") or c.get("base_url", "")
    if not url:
        print("확인할 주소가 없습니다. python tools/check_deploy.py https://아이디.github.io/저장소/")
        return 2
    got = look(url, tries=6)
    for p in got["pages"]:
        print(f"  HTTP {p['status'] or '열리지 않음'}  {p['kind']}  {got['url']}{p['path']}")
    print(f"  robots.txt  {got['robots']}\n  sitemap.xml  {got['sitemap']}쪽")
    for w in got["wrong"]:
        print("  틀림  " + w)
    if not got["wrong"]:
        print("모두 열리고, noindex도 robots.txt 차단도 없습니다")
    (ROOT / "data" / "deploy.json").write_text(json.dumps(got, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    readme.refresh(Site(base_url=got["url"], repo_url=c.get("repo_url", "")), ROOT / "README.md", c.get("video_url", ""))
    return 1 if got["wrong"] else 0


if __name__ == "__main__":
    sys.exit(main())
