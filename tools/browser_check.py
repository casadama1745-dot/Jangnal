"""실제 브라우저로 손이 가는 부분을 눌러 본다. (test.py와 달리 Playwright와 Chrome이 있어야 한다)

    pip install playwright
    python tools/browser_check.py
"""

from __future__ import annotations

import functools
import http.server
import re
import sys
import threading
from datetime import timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jangnal import dates  # noqa: E402

FAILED = []


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def check(name: str, ok, detail="") -> None:
    print(("  좋음  " if ok else "  틀림  ") + name + (f" — {detail}" if detail and not ok else ""))
    if not ok:
        FAILED.append(name)


def main() -> int:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "docs")))
    server.handle_error = lambda *a: None  # 화면을 옮기면 받다 만 파일의 연결이 끊긴다
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    today = dates.today()
    iso = lambda n: str(today + timedelta(days=n))  # noqa: E731

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        phone = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True, locale="ko-KR", timezone_id="Asia/Seoul")
        errors = []

        def page(**more):
            ctx = browser.new_context(**{**phone, **more})
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            return ctx, pg

        shown = "document.querySelector('.sheet:not(.going)').dataset.date"

        print("일력")
        ctx, pg = page()
        pg.goto(base)
        pg.wait_for_function(f"{shown} === '{today}'")
        check("오늘 날짜가 걸려 있다", pg.evaluate(shown) == str(today))
        pg.wait_for_timeout(500)
        pg.click("a.tear")
        pg.wait_for_function(f"{shown} === '{iso(1)}'")
        check("뜯으면 내일이 나온다", True)
        check("주소가 그 날짜로 바뀐다", pg.url.endswith(f"/day/{iso(1)}/"), pg.url)
        want = dates.cycle_of(today + timedelta(days=1))
        check("벽 색이 장날 묶음을 따라간다", pg.evaluate("document.body.dataset.cycle") == want)
        pg.wait_for_timeout(900)
        check("뜯긴 종이는 치워진다", pg.locator(".sheet").count() == 1)
        links = pg.eval_on_selector_all("a[href]", "els => els.map(a => a.href).filter(h => h.includes('/day/') && !/\\/day\\/\\d{4}-\\d\\d-\\d\\d\\/(#.*)?$/.test(h))")
        check("뜯은 뒤에도 링크가 틀어지지 않는다", not links, links[:3])

        pg.evaluate("scrollTo({ top: 0, behavior: 'instant' })")
        box = pg.locator("#stack").bounding_box()
        y = box["y"] + 120
        pg.mouse.move(box["x"] + 260, y)
        pg.mouse.down()
        pg.mouse.move(box["x"] + 120, y + 4, steps=8)
        pg.mouse.up()
        pg.wait_for_function(f"{shown} === '{iso(2)}'")
        check("옆으로 밀어도 뜯긴다", True)
        pg.wait_for_timeout(900)
        pg.go_back()
        pg.wait_for_function(f"{shown} === '{iso(1)}'")
        check("뒤로 가면 앞 장이 돌아온다", True)
        pg.click(".back")
        pg.wait_for_function(f"{shown} === '{today}'")
        check("어제 장으로 돌아간다", True)

        first = pg.inner_text(".pick-name")
        if pg.is_visible(".other"):
            pg.click(".other")
            check("다른 고을을 누르면 바뀐다", pg.inner_text(".pick-name") != first)
        pg.select_option("#from", label="부산")
        km = [int(x) for x in re.findall(r"직선 (\d+)km", " ".join(pg.locator("#ledger .quiet .km").all_inner_texts()))]
        check("떠나는 곳을 고르면 가까운 순이 된다", km and km == sorted(km), km[:5])
        check("맨 앞 고을도 가장 가까운 곳으로 바뀐다", pg.inner_text(".pick-name") == pg.locator("#ledger .quiet .row-name").first.inner_text())

        print("고을")
        pg.click(".btn.go")
        pg.wait_for_selector("#town")
        check("고른 날짜를 들고 고을로 간다", f"d={today}" in pg.url, pg.url)
        check("그 날짜가 골라져 있다", pg.get_attribute(".chip[aria-pressed=true]", "data-date") == str(today))
        pg.locator(".market .circle").first.click()
        check("동그라미를 칠 수 있다", "지우기" in pg.locator(".market .circle").first.inner_text())
        days = [int(x) for x in pg.locator(".market").first.get_attribute("data-days").split(",")]
        day = dates.upcoming(days, today, 1)[0]
        pg.goto(f"{base}day/{day}/")
        pg.wait_for_selector(".numeral svg")
        check("그 장날 일력에 동그라미가 보인다", pg.is_visible(".mine"))
        ctx.close()

        print("둘이 이 장날 가기")
        share = "window.sent = []; navigator.share = async d => { sent.push(d) }"
        ctx, pg = page()
        pg.add_init_script(share)
        pg.goto(base)
        pg.wait_for_function(f"{shown} === '{today}'")
        pg.click(".btn.go")
        pg.wait_for_selector("#town")
        pg.locator(".coming li:nth-child(2) .chip").click()
        day = pg.get_attribute(".chip[aria-pressed=true]", "data-date")
        pg.click("#pair")
        pg.wait_for_selector("#meet.live")
        check("고른 날짜가 약속장에 적힌다", pg.get_attribute(".slip.on", "data-date") == day and pg.url.endswith(f"#{day}"), pg.url)
        check("시장 입구와 시각이 이미 적혀 있다", pg.inner_text(".slip.on .slip-pen") == "오전 10시, 시장 입구에서", pg.inner_text(".slip.on .slip-pen"))
        pg.locator("[name=t][value='1100']").check(force=True)
        pg.click("#send")
        pg.wait_for_selector("#meet[data-state=sent]")
        first = pg.evaluate("sent[0].url")
        check("보낸 주소에 날짜와 시각과 만날 곳이 있다", all(x in first for x in ("say=come", "t=1100", "p=gate", f"#{day}")), first)
        check("보낸 사람에게는 반쪽만 남는다", pg.locator(".slip.on .half.right").evaluate("e => getComputedStyle(e).opacity !== '1' || !!e.getAnimations().length"))
        pg.goto(f"{base}day/{day}/")
        pg.wait_for_selector(".mine a")
        check("보낸 약속이 그날 일력에 적힌다", "둘이" in pg.inner_text(".mine") and pg.is_visible("#promise"), pg.inner_text(".mine"))

        them, other = page(accept_downloads=True)
        other.add_init_script(share)
        other.goto(first)
        other.wait_for_selector("#meet[data-state=come]")
        check("받은 사람은 무엇을 할지 바로 안다", other.is_visible("#yes") and other.is_visible("#no") and not other.is_visible("#send"))
        other.click("#yes")
        other.wait_for_selector("#meet[data-state=yes] .slip.on .ring")
        check("갈게요 하면 반쪽이 붙고 동그라미가 쳐진다", True)
        google = other.get_attribute("#to-google", "href")
        flat = day.replace("-", "")
        check("구글 캘린더에 같은 날과 시각이 들어간다", f"{flat}T110000%2F{flat}T130000" in google, google[:160])
        with other.expect_download() as got:
            other.click("#to-file")
        ics = Path(got.value.path()).read_text(encoding="utf-8")
        check("달력 파일도 같은 때다 (UTC 02시)", f"DTSTART:{flat}T020000Z" in ics and "BEGIN:VALARM" in ics and all(len(x.encode()) <= 75 for x in ics.splitlines()), ics[:200])
        other.click("#reply")
        yes = other.evaluate("sent[0].url")
        other.goto("about:blank")  # 같은 주소로 가면 화면을 새로 열지 않는다
        other.goto(first)
        other.wait_for_selector("#meet[data-state=come]")
        other.click("#no")
        other.wait_for_selector("#meet[data-state=again]")
        offered = [x.get_attribute("data-date") for x in other.locator("#again-days .chip").all()]
        check("어렵다고 하면 다음 장날 다섯을 보여 준다", len(offered) == 5 and day not in offered, offered)
        other.locator("#again-days .chip").nth(2).click()
        other.click("#propose")
        other.wait_for_selector("#meet[data-state=sent]")
        second = other.evaluate("sent[0].url")
        check("다음 장날로 되보낸다", "say=next" in second and f"was={day}" in second and second.endswith(f"#{offered[2]}"), second)
        them.close()

        pg.goto(second)
        pg.wait_for_selector("#meet[data-state=next]")
        check("되받은 사람도 그 자리에서 답한다", "어렵다고 합니다" in pg.inner_text("#meet-say").replace("\xa0", " ") and pg.is_visible("#yes"), pg.inner_text("#meet-say"))
        pg.goto(yes)
        pg.wait_for_selector("#meet[data-state=yes]")
        pg.goto(base)
        pg.wait_for_selector("#promise a")
        check("답장을 열면 첫 화면에 약속이 붙는다", "둘 다 가기로 했습니다" in pg.inner_text("#promise"), pg.inner_text("#promise"))
        ctx.close()

        ctx, pg = page()
        pg.add_init_script("delete Navigator.prototype.share; Object.defineProperty(navigator, 'clipboard', { value: { writeText: async () => { throw new Error() } } })")
        pg.goto(first)
        pg.click("#yes")
        pg.click("#reply")
        pg.wait_for_selector("#by-hand input:visible")
        check("공유도 복사도 막히면 주소를 보여 준다", "say=yes" in pg.input_value("#by-hand input"))
        old = str(dates.upcoming([int(x) for x in pg.get_attribute("#meet", "data-days").split(",")], today - timedelta(days=40), 1)[0])
        pg.goto(first.split("#")[0] + f"#{old}")
        pg.reload()
        pg.wait_for_selector("#meet[data-state=past]")
        check("지난 약속장은 지났다고 하고 다음 장날을 고르게 한다", pg.locator("#again-days .chip").count() == 5 and pg.is_visible("#propose"))
        ctx.close()

        ctx, pg = page(java_script_enabled=False)
        pg.goto(first)
        check("스크립트가 없어도 그 날짜의 약속장이 펼쳐진다", pg.locator(".slip:visible").count() == 1 and pg.locator(".slip:visible").get_attribute("data-date") == day and pg.locator(".slip:visible .static a").count() >= 3)
        ctx.close()

        print("불린 이름")
        ctx, pg = page()
        pg.goto(base)
        pg.locator("#names .row-name").last.click()
        pg.wait_for_selector(".named")
        check("이름을 누르면 질문과 장날이 함께 나온다", pg.locator(".tight a[href*='/q/']").count() >= 1 and pg.locator("a[href*='/town/']").count() >= 1, pg.url)
        ctx.close()

        print("막힐 때")
        ctx, pg = page()
        pg.goto(base)
        pg.wait_for_timeout(700)
        far = iso(5)
        pg.route(f"**/day/{far}/", lambda r: r.abort())
        pg.fill("#when", far)
        pg.wait_for_selector("#stuck:not([hidden])")
        check("못 불러오면 말해 준다", "덜 뜯겼습니다" in pg.inner_text("#stuck"), pg.inner_text("#stuck"))
        check("보던 장은 그대로 있다", pg.evaluate(shown) == str(today))
        pg.unroute(f"**/day/{far}/")
        pg.click("#stuck button")
        pg.wait_for_function(f"{shown} === '{far}'")
        check("다시 뜯기로 이어진다", not pg.is_visible("#stuck"))
        ctx.close()

        ctx, pg = page()
        pg.route("**/api.open-meteo.com/**", lambda r: r.fulfill(status=500, body="{}"))
        town = pg.goto(base) and pg.locator("#ledger .quiet .row-name").first.get_attribute("href")
        pg.goto(town)
        pg.wait_for_selector("#weather button")
        check("날씨가 실패하면 말해 준다", "못 물어봤습니다" in pg.inner_text("#weather"))
        ctx.close()

        ctx, pg = page(java_script_enabled=False)
        pg.goto(base)
        check("스크립트가 없어도 고을과 다음 장 링크가 있다", pg.is_visible(".pick-name") and "/day/" in pg.get_attribute("a.tear", "href") or "day/" in pg.get_attribute("a.tear", "href"))
        ctx.close()

        ctx, pg = page(viewport={"width": 320, "height": 640})
        for path in ("", f"day/{iso(2)}/", "unnamed/", "cycle/2-7/", "method/", "q/", "town/goseong-gw/", "look/", "e/", "e/에버랜드/", f"meet/hwasun-dd6a00/#{day}"):
            pg.goto(base + path)
            over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(f"320px에서 옆으로 넘치지 않는다: /{path}", over <= 0, over)
        small = pg.goto(base) and pg.evaluate("""[...document.querySelectorAll('.btn, .tear, .jump a, .top a, select, input')]
            .filter(e => e.offsetParent && e.getBoundingClientRect().height < 40).map(e => e.className + e.textContent.trim().slice(0, 12))""")
        check("누르는 곳이 40px보다 작지 않다", not small, small)
        ctx.close()

        ctx, pg = page(viewport={"width": 360, "height": 640})
        low = {}
        for path in ("", *(f"day/{iso(n)}/" for n in range(1, 11))):
            pg.goto(base + path)
            pg.wait_for_function("document.fonts.status === 'loaded'")
            low[path or "/"] = pg.locator(".sheet .btn.go").evaluate("e => e.getBoundingClientRect().bottom")
        check("360×640에서 '이 장 보러 가기'가 첫 화면에 있다", max(low.values()) <= 640, low)
        ctx.close()
        check("스크립트 오류가 없다", not errors, errors[:3])
        browser.close()
    server.shutdown()
    print(f"\n틀린 것 {len(FAILED)}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
