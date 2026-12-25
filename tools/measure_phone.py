"""가로 360px 휴대폰의 첫 화면을 실제 브라우저로 열어 글자 크기와 여백을 잰다.

    pip install playwright          (Chrome이 깔려 있어야 한다)
    python tools/measure_phone.py   → data/phone.json, static/look/phone-360.png
                                      README와 '일력 읽는 법'(/look/)이 이 값을 읽는다. 스타일을 고치면 다시 잰다.

본보기는 화순이다. 끝자리 5·10일에는 능주장과 사평장이 함께 서서 장 이름이 두 줄이 된다.
본보기 한 장만 맞추지 않도록, 미리 만들어 둔 모든 날짜와 전국 장 이름을 같은 화면에 넣어 단추가 첫 화면에 남는지도 본다.
"""

from __future__ import annotations

import functools
import http.server
import json
import sys
import threading
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jangnal import dates  # noqa: E402
from jangnal.site import Site  # noqa: E402

WIDE, FOLD = 360, 640  # 주소창이 떠 있는 작은 휴대폰
TOWN = "hwasun"
# 읽는 차례대로: (이름, 선택자)
PARTS = [("날짜", ".numeral"), ("요일", ".weekday"), ("고을 이름", ".pick-name"), ("장 이름", ".pick-markets"), ("까닭 한 줄", ".pick-line"), ("‘이 장 보러 가기’", ".btn.go")]
MEASURE = """parts => {
  const sheet = document.querySelector('.sheet')
  const box = s => sheet.querySelector(s).getBoundingClientRect()
  return {
    rows: parts.map(([what, s]) => {
      const e = sheet.querySelector(s), r = box(s), inner = e.querySelector('li, a, span') ?? e
      return { what, says: [...(e.matches('ul') ? e.querySelectorAll('b') : [e])].map(x => x.innerText.trim()).join(' / '), size: Math.round(parseFloat(getComputedStyle(s === '.numeral' || s === '.btn.go' ? e : inner).fontSize)),
        top: Math.round(r.top), height: Math.round(r.height), bottom: Math.round(r.bottom), lines: e.matches('ul') ? e.children.length : 1 }
    }),
    outside: Math.round(sheet.getBoundingClientRect().left), inside: parseFloat(getComputedStyle(sheet).paddingLeft),
    over: document.documentElement.scrollWidth - innerWidth,
  }
}"""
# 그림 오른쪽에 잰 값을 적는 도면. 글자가 겹치지 않게 위에서부터 자리를 민다
PLAN = """<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/static/fonts.css"><style>
* { margin: 0; box-sizing: border-box; }
body { width: 640px; height: 680px; background: #fdfdfb; color: #181611; font: 400 13px/18px JangnalSans, sans-serif; position: relative; word-break: keep-all; }
img { position: absolute; left: 16px; top: 24px; width: 360px; height: 640px; outline: 1px solid #181611; }
p { position: absolute; left: 432px; width: 200px; }
b { display: block; font: 800 16px/20px Hahmlet, serif; }
i { position: absolute; height: 1px; background: #cf2a27; }
i.up { width: 1px; }
.cap { left: 16px; top: 3px; width: 360px; text-align: center; font-size: 12px; }
</style><p class="cap">가로 360px, 세로 640px</p><img src="/__shot__">"""


class Handler(http.server.SimpleHTTPRequestHandler):
    shot = b""

    def log_message(self, *a):
        pass

    def do_GET(self):
        extra = {"/__shot__": ("image/png", self.shot), "/__plan__": ("text/html; charset=utf-8", PLAN.encode("utf-8"))}.get(self.path)
        if not extra:
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", extra[0])
        self.end_headers()
        self.wfile.write(extra[1])


def main() -> int:
    site = Site()
    days = sorted(p.name for p in (ROOT / "docs" / "day").iterdir())
    two = [d for d in site.leads if site.leads[d] == TOWN and str(d) in days and len(site.rows(d)[0]["markets"]) == 2 and d >= site.today]
    if not two:
        raise SystemExit(f"앞으로 {len(days)}일 안에 {TOWN}이 두 장으로 맨 앞에 걸리는 날이 없습니다. TOWN을 바꾸세요")
    day = two[0]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT / "docs")))
    server.handle_error = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        ctx = browser.new_context(viewport={"width": WIDE, "height": FOLD}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul", reduced_motion="reduce")
        page = ctx.new_page()

        def open_(path: str) -> dict:
            page.goto(base + path)
            page.wait_for_function("document.fonts.status === 'loaded'")
            return page.evaluate(MEASURE, PARTS)

        # 다른 날도 모두: 단추 아래끝, 옆 넘침
        worst, bad = (0, ""), []
        for d in days:
            got = open_(f"day/{d}/")
            bottom = got["rows"][-1]["bottom"]
            worst = max(worst, (bottom, d))
            if bottom > FOLD or got["over"] > 0:
                bad.append((d, bottom, got["over"]))
        # 전국 장 이름이 저마다 한 줄에 들어가나
        names = [[m["name"], m["since"]] for v in site.fixed.values() for m in v]
        page.goto(f"{base}day/{day}/")
        wraps = page.evaluate("""async names => {
          await document.fonts.ready
          const ul = document.querySelector('.pick-markets'), li = ul.firstElementChild.cloneNode(true), one = ul.firstElementChild.offsetHeight, out = []
          ul.append(li)
          for (const [name, since] of names) {
            li.innerHTML = `<b></b>${since ? `<span>${since}년부터</span>` : ''}`
            li.firstElementChild.textContent = name
            const b = li.firstElementChild.getBoundingClientRect(), after = li.children[1]?.getBoundingClientRect().left ?? li.getBoundingClientRect().right
            if (li.offsetHeight > one || b.right > after) out.push(name)
          }
          return out
        }""", names)

        got = open_(f"day/{day}/")
        home = open_("")
        Handler.shot = (page.goto(f"{base}day/{day}/"), page.wait_for_function("document.fonts.status === 'loaded'"), page.screenshot())[2]

        rows = got["rows"]
        for a, b in zip(rows, rows[1:] + [None]):
            a["gap"] = b["top"] - a["bottom"] if b else FOLD - a["bottom"]
        plan = browser.new_context(viewport={"width": 640, "height": 680}, device_scale_factor=2).new_page()
        plan.goto(base + "__plan__")
        plan.evaluate("""([rows, inside, outside]) => {
          let free = 24
          for (const r of rows) {
            const mid = 24 + r.top + r.height / 2, y = Math.max(free, mid - 20)
            const p = document.createElement('p')
            p.style.top = y + 'px'
            p.innerHTML = `<b>${r.what} ${r.size}px</b>위에서 ${r.top}~${r.bottom}px${r.lines > 1 ? `, ${r.lines}줄` : ''}<br>${r === rows.at(-1) ? '화면 끝까지' : '아래 여백'} ${r.gap}px`
            document.body.append(p)
            const line = (x, top, w, h) => { const i = document.createElement('i'); Object.assign(i.style, { left: x + 'px', top: top + 'px', width: w + 'px', height: h + 'px' }); document.body.append(i) }
            line(362, mid, 34, 1)
            line(396, Math.min(mid, y + 10), 1, Math.abs(mid - y - 10) + 1)
            line(396, y + 10, 28, 1)
            free = y + 64
          }
        }""", [rows, got["inside"], got["outside"]])
        plan.wait_for_function("document.fonts.status === 'loaded' && document.querySelector('img').complete")
        plan.wait_for_timeout(200)
        target = ROOT / "static" / "look" / "phone-360.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        plan.screenshot(path=str(target))
        browser.close()
    server.shutdown()
    im = Image.open(target).convert("RGB")
    im.quantize(colors=128, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(target, optimize=True)

    pick = site.rows(day)[0]
    data = {
        "width": WIDE, "fold": FOLD, "measured": str(dates.today()), "date": str(day), "date_text": f"{day.month}월 {day.day}일 {dates.WEEKDAYS[day.weekday()]}요일",
        "town": pick["label"], "markets": [m["name"] for m in pick["markets"]], "outside": got["outside"], "inside": round(got["inside"]), "rows": rows,
        "button_bottom": rows[-1]["bottom"], "home_button_bottom": home["rows"][-1]["bottom"],
        "days": len(days), "worst": worst[0], "names": len(names), "longest": max((n for n, _ in names), key=len), "image": [im.width, im.height],
    }
    (ROOT / "data" / "phone.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for r in rows:
        print(f"  {r['what']}: {r['size']}px, 위에서 {r['top']}~{r['bottom']}px, 아래 여백 {r['gap']}px")
    print(f"  {len(days)}일 치 가운데 단추가 가장 낮은 날은 {worst[1]} ({worst[0]}px), 첫 화면은 {data['home_button_bottom']}px. 장 이름 {len(names)}개 가운데 한 줄을 넘는 것 {len(wraps)}개")
    if bad or wraps:
        print("  첫 화면을 벗어남:", bad[:5], wraps[:5])
        return 1
    print("python build.py를 한 번 돌리면 README와 /look/에 적힙니다")
    return 0


if __name__ == "__main__":
    sys.exit(main())
