"""시연 영상을 찍는다. docs/에 있는 사이트를 실제 브라우저로 눌러 보며 녹화한다.

    pip install playwright          (Chrome이 깔려 있어야 한다)
    python tools/record_demo.py     → demo/demo.webm (1920×1080, 소리 없음, YouTube에 그대로 올릴 수 있음)
                                      견본 데이터면 demo/sample.webm

장면을 영상으로 묶는 데는 ffmpeg를 쓴다. 따로 깔지 않았으면 Playwright가 받아 둔 것을 찾아 쓴다.

화면 속 숫자와 설명은 모두 data/genrank.json에서 온다. 데이터가 바뀌면 다시 찍는다.
"""

from __future__ import annotations

import functools
import http.server
import os
import shutil
import subprocess
import sys
import threading
from datetime import timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from build import config  # noqa: E402
from jangnal import dates, say  # noqa: E402
from jangnal.site import Site  # noqa: E402

STAGE = """<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/static/fonts.css">
<style>
* { box-sizing: border-box; margin: 0; }
body { --wall: #ecbc3c; --on: #181611; font-family: JangnalSans, sans-serif; word-break: keep-all; }
/* clip이라야 한다. 안에 든 화면이 #날짜로 열릴 때 무대까지 따라 움직이지 않게 */
main { position: fixed; inset: 0; overflow: clip; background: var(--wall); color: var(--on); transition: background-color .5s; }
body[data-cycle="1-6"] { --wall: #2c669e; --on: #fff; } body[data-cycle="2-7"] { --wall: #b23f2b; --on: #fff; } body[data-cycle="3-8"] { --wall: #9ccaba; }
body[data-cycle="5-10"] { --wall: #4c7a33; --on: #fff; }
.say { position: absolute; left: 130px; top: 0; width: 1080px; height: 1080px; display: flex; flex-direction: column; justify-content: center; transition: opacity .3s; }
.say.off { opacity: 0; }
.say h1 { font: 900 96px/1.22 Hahmlet; letter-spacing: -.03em; text-wrap: balance; }
.say p { font-size: 38px; line-height: 1.55; margin-top: 30px; text-wrap: balance; }
.name { position: absolute; left: 130px; top: 70px; font: 900 34px/1 Hahmlet; }
.src { position: absolute; left: 130px; bottom: 64px; font-size: 26px; }
.phone { position: absolute; top: 21px; width: 492px; height: 1037px; border: 12px solid #181611; border-radius: 46px; overflow: hidden; background: #181611; transition: left .7s cubic-bezier(.3, .7, .3, 1); }
.phone.a { left: 1290px; } .phone.b { left: 1980px; }
/* 약속장을 주고받는 장면: 휴대폰 두 대 */
.two .phone.a { left: 700px; } .two .phone.b { left: 1310px; }
.two .say { left: 100px; width: 540px; } .two .say h1 { font-size: 66px; } .two .say p { font-size: 30px; }
.two .name, .two .src { left: 100px; } .two .src { width: 560px; font-size: 22px; line-height: 1.5; }
iframe { width: 390px; height: 844px; border: 0; transform: scale(1.2); transform-origin: 0 0; background: #fff; }
.dot { position: absolute; left: 1500px; top: 900px; width: 62px; height: 62px; margin: -31px; border-radius: 50%; background: rgba(24, 22, 17, .22); border: 4px solid rgba(24, 22, 17, .55);
  opacity: 0; transition: left .5s, top .5s, opacity .25s, transform .12s; pointer-events: none; }
.dot.on { opacity: 1; } .dot.press { transform: scale(.72); }
</style>
<main>
<p class="name">가는 날이 장날</p>
<div class="say off"><h1></h1><p></p></div>
<div class="phone a"><iframe id="a" src="/unnamed/"></iframe></div>
<div class="phone b"><iframe id="b" src="/method/"></iframe></div>
<p class="src">__SRC__</p>
<div class="dot"></div>
</main>
<script>
const box = document.querySelector('.say'), dot = document.querySelector('.dot'), frame = document.querySelector('#a')
setInterval(() => { try { document.body.dataset.cycle = frame.contentDocument.body.dataset.cycle } catch {} }, 60)
function caption(title, text) {
  box.classList.add('off')
  setTimeout(() => { box.querySelector('h1').innerText = title; box.querySelector('p').textContent = text; box.classList.remove('off') }, 300)
}
function move(x, y) { dot.classList.add('on'); dot.style.left = x + 'px'; dot.style.top = y + 'px' }
function press(down) { dot.classList.toggle('press', down) }
function rest() { dot.classList.remove('on') }
</script>"""


class Handler(http.server.SimpleHTTPRequestHandler):
    stage = b""

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path != "/__stage__":
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(self.stage)


def ffmpeg() -> str:
    homes = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH", ""), os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright"), "~/.cache/ms-playwright", "~/Library/Caches/ms-playwright"]
    found = [str(f) for h in homes if h for f in sorted(Path(h).expanduser().glob("ffmpeg-*/ffmpeg-*"), reverse=True)]
    path = shutil.which("ffmpeg") or next(iter(found), None)
    if not path:
        raise SystemExit("ffmpeg를 찾지 못했습니다. 'playwright install ffmpeg'를 한 번 돌린 뒤 다시 하세요")
    return path


class Film:
    """화면이 바뀔 때마다 오는 장면을 모아, 초당 30장짜리 영상으로 묶는다."""

    FPS = 30
    HOLD = 3.8  # 멈춘 화면에서는 새 장면이 오지 않아, 마지막 장면을 이만큼 붙잡아 둔다

    def __init__(self):
        self.shots: list[tuple[float, bytes]] = []

    def take(self, frame) -> None:
        at = frame["timestamp"] / 1000  # 천분의 일 초로 온다
        if not self.shots or at - self.shots[-1][0] >= 0.8 / self.FPS:
            self.shots.append((at, frame["data"]))

    def save(self, out: Path) -> float:
        start, seconds, i = self.shots[0][0], self.shots[-1][0] - self.shots[0][0] + self.HOLD, 0
        if not 10 < seconds < 300:
            raise SystemExit(f"녹화 길이가 이상합니다 ({seconds:.0f}초). Playwright 판이 바뀌었는지 보세요")
        cut = subprocess.Popen(
            [ffmpeg(), "-loglevel", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(self.FPS), "-i", "pipe:0",
             "-c:v", "vp8", "-b:v", "7M", "-qmin", "0", "-qmax", "36", "-crf", "6", "-deadline", "good", "-cpu-used", "3", "-threads", "6", str(out)],
            stdin=subprocess.PIPE)
        for n in range(int(seconds * self.FPS) + 1):
            while i + 1 < len(self.shots) and self.shots[i + 1][0] - start <= n / self.FPS:
                i += 1
            cut.stdin.write(self.shots[i][1])
        cut.stdin.close()
        if cut.wait():
            raise SystemExit("영상으로 묶지 못했습니다")
        return seconds


class Hand:
    """화면을 누르는 손. 눈이 따라올 수 있게 점을 먼저 옮기고 누른다."""

    def __init__(self, page):
        self.page = page
        self.app, self.them = page.frame_locator("#a"), page.frame_locator("#b")

    def say(self, title: str, text: str = "", hold: float = 3.0):
        self.page.evaluate("([a, b]) => caption(a, b)", [title, text])
        self.wait(0.3 + hold)

    def wait(self, seconds: float):
        self.page.wait_for_timeout(seconds * 1000)

    def spot(self, selector: str, app=None) -> tuple[float, float]:
        b = (app or self.app).locator(selector).first.bounding_box()
        return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2

    def move(self, x: float, y: float):
        self.page.evaluate("([x, y]) => move(x, y)", [x, y])
        self.wait(0.6)

    def tap(self, selector: str, after: float = 1.0, app=None):
        x, y = self.spot(selector, app)
        self.move(x, y)
        self.page.evaluate("press(true)")
        self.wait(0.12)
        self.page.mouse.click(x, y)
        self.page.evaluate("press(false)")
        self.wait(0.2)
        self.page.evaluate("rest()")
        self.wait(after)

    def tear(self, after: float = 1.3):
        """종이를 옆으로 밀어 뜯는다."""
        x, y = self.spot(".sheet:not(.going) .numeral")
        self.move(x + 90, y)
        self.page.evaluate("press(true)")
        self.page.mouse.move(x + 90, y)
        self.page.mouse.down()
        for i in range(1, 15):
            self.page.mouse.move(x + 90 - i * 14, y + i)
            self.page.evaluate("([x, y]) => { dot.style.transition = 'none'; move(x, y) }", [x + 90 - i * 14, y + i])
            self.wait(0.02)
        self.page.mouse.up()
        self.page.evaluate("dot.style.transition = ''; press(false); rest()")
        self.wait(after)

    def go(self, path: str, ready: str, phone: str = "a"):
        """휴대폰 안의 화면만 옮긴다. 글꼴까지 온 뒤에 이어 간다."""
        self.page.evaluate("([id, p]) => { document.getElementById(id).contentWindow.location.href = p }", [phone, path])
        self.wait(0.2)
        (self.app if phone == "a" else self.them).locator(ready).first.wait_for()
        self.page.wait_for_function("id => document.getElementById(id).contentDocument.fonts.status === 'loaded'", arg=phone)

    def phones(self, two: bool):
        self.page.evaluate("two => document.body.classList.toggle('two', two)", two)
        self.wait(0.8)

    def scroll(self, selector: str, gap: int = 24, after: float = 1.4):
        self.app.locator(selector).first.evaluate("(e, gap) => scrollTo({ top: e.getBoundingClientRect().top + scrollY - gap, behavior: 'smooth' })", gap)
        self.wait(after)


def play(h: Hand, site: Site) -> None:
    f, tell, answers = site.facts(), site.tell, say.comma(site.g["pool"]["answers"])
    ai, n = tell.ai, len(f["zero"])

    title = f"시·군 {f['total']}곳 가운데\n{n}곳은 AI가 {tell.week_word}에\n한 번도 안 불렀습니다" if n else "AI가 거의 안 부른\n고을이 있습니다"
    h.say(title, f"AI {ai}에게 갈 곳을 묻고 답변 {answers}건을 모두 세었습니다. 진한 이름이 안 불린 고을입니다.", 1.6)
    h.scroll(".wallnames .names a:nth-child(60)", 60, 2.4)
    h.scroll(".wallnames .names a:nth-child(110)", 60, 2.0)

    h.go("/", ".pick-name")
    talk = f"그 답에 5일장 얘기는 {f['talk']}건뿐이었습니다. " if f["talk"] and f["talk_rare"] else ""
    h.say("그래도 장은 섭니다", talk + "안 불린 고을 가운데 오늘 장이 서는 곳을 일력에 적었습니다.", 3.6)
    h.say("종이를 뜯으면\n다음 장날", "5일장은 닷새마다 돌아와서, 날마다 다른 고을이 나옵니다.", 0.4)
    h.tear()
    h.tear(1.6)

    h.say("이번 토요일에\n어디 갈까", "떠나는 곳을 고르면 가까운 고을부터 보여 줍니다.", 0.4)
    h.scroll(".ways", 330, 1.0)
    h.tap("[data-jump=sat]", 1.0)
    h.move(*h.spot("#from"))
    h.app.locator("#from").select_option(label="대전")
    h.page.evaluate("rest()")
    h.wait(0.8)
    h.scroll("#desk", 60, 1.8)

    h.tap(".sheet .btn.go", 0.2)
    h.app.locator("#pair").wait_for()
    h.say("같이 갈 사람이\n있다면", "가는 날을 고르고 ‘둘이 이 장날 가기’를 누릅니다.", 1.2)
    h.scroll("#plan", 24, 1.4)
    day, link = h.app.locator(".chip[aria-pressed=true]").get_attribute("data-date"), h.app.locator("#pair").get_attribute("href")
    h.tap("#pair", 0.2)
    h.app.locator("#meet.live").wait_for()
    h.wait(1.0)

    meet = "/" + link.split("/", 3)[3].split("#")[0]
    h.go(f"{meet}?say=come&t=1000&p=gate#{day}", "#meet[data-state=come]", "b")
    h.say("날짜를 반으로 뜯어\n보냅니다", "장날, 시각, 시장 입구가 적힌 약속장입니다. 가입도 앱도 없이 주소 하나로 갑니다.", 1.6)
    h.tap("#send", 1.4)
    h.phones(True)
    h.say("받은 사람은\n‘갈게요’ 한 번", "같은 장날이 달력에 들어갑니다. 어려우면 다음 장날을 골라 되보냅니다.", 1.6)
    h.tap("#yes", 2.6, h.them)
    h.go(f"{meet}?say=yes&t=1000&p=gate#{day}", "#meet[data-state=yes] .ring")
    h.say("두 반쪽이\n맞았습니다", "", 2.6)
    h.phones(False)

    h.go(f"/day/{day}/", ".numeral svg")
    h.say("약속한 날은\n일력에 남습니다", "그날 종이에 손으로 친 동그라미와 약속이 적힙니다.", 2.8)

    town = h.app.locator(".pick-name a").get_attribute("href")
    town = "/" + town.split("/", 3)[3] if town.startswith("http") else town
    h.go(town, ".proof")
    h.say("정말 안 불렸는지\n눌러 볼 수 있습니다", "AI가 대신 부른 고을과, GenRank.com에 공개된 답변 원문 링크입니다.", 0.4)
    h.scroll(".proof", 24, 3.6)

    famous = site.famous()
    x = next((x for x in famous if x["called"] == 0), famous[0])
    h.go("/", "#names")
    h.say("늘 나오는 이름\n옆에도 장이 섭니다", f"{say.josa(x['name']['name'], '은/는')} {x['name']['n']}번 불렸습니다. {'거기 걸친' if x['name']['spread'] else '같은'} 고을의 장날이 바로 이어집니다.", 0.2)
    h.scroll("#names", 24, 1.6)
    h.tap(f"#names .row:nth-child({famous.index(x) + 1}) .row-name", 3.0)

    h.go("/", ".pick-name")
    where = site.base_url.removeprefix("https://").rstrip("/") if site.base_url else ""
    h.say("AI가 안 불러도,\n장은 섭니다", where or "하루 한 장씩 뜯어 보는 5일장 일력", 1.0)


def main() -> int:
    c = config()
    site = Site(base_url=c.get("base_url", ""))
    note = "견본 데이터로 찍은 영상 — 실제 데이터 아님" if site.g["sample"] else f"출처: GenRank.com ({site.g['week_start']} 주 측정) · 장날: 공공데이터포털"
    Handler.stage = STAGE.replace("__SRC__", note).encode("utf-8")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT / "docs")))
    server.handle_error = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out = ROOT / "demo" / ("sample.webm" if site.g["sample"] else "demo.webm")
    out.parent.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_context(viewport={"width": 1920, "height": 1080}, locale="ko-KR", timezone_id="Asia/Seoul", permissions=["clipboard-read", "clipboard-write"]).new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/__stage__")
        hand = Hand(page)
        hand.app.locator(".wallnames").wait_for()
        hand.scroll(".wallnames", 16, 1.6)
        film = Film()
        page.screencast.start(on_frame=film.take, quality=92, size={"width": 1920, "height": 1080})
        play(hand, site)
        page.screencast.stop()
        browser.close()
    server.shutdown()
    seconds = film.save(out)
    print(f"{out.relative_to(ROOT)} 저장 ({seconds:.0f}초, {out.stat().st_size / 1e6:.1f}MB)" + (" — 견본 데이터로 찍었습니다. 실제 데이터를 읽은 뒤 다시 찍으세요" if site.g["sample"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
