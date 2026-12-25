"""공유 그림(1200×630). 벽에 걸린 일력 한 장을 페이지마다 따로 그린다."""

from __future__ import annotations

import random
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .dates import WEEKDAYS

W, H = 1200, 630
INK = {"black": "#181611", "blue": "#1d4f9c", "red": "#cf2a27"}
PAPER, RED, GREY, SHADE = "#fdfdfb", "#cf2a27", "#6d685e", "#0f0e0b"
WALL = {"1-6": "#2c669e", "2-7": "#b23f2b", "3-8": "#9ccaba", "4-9": "#ecbc3c", "5-10": "#4c7a33"}
ON_WALL = {"1-6": "#ffffff", "2-7": "#ffffff", "3-8": "#181611", "4-9": "#181611", "5-10": "#ffffff"}


class Artist:
    def __init__(self, fonts: Path, out: Path, sample: bool):
        self.fonts, self.out, self.sample = fonts, out, sample
        out.mkdir(parents=True, exist_ok=True)
        self.pool, self.waiting = ThreadPoolExecutor(6), deque()

    @lru_cache(maxsize=64)
    def font(self, name: str, size: int) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(str(self.fonts / f"{name}.ttf"), size)

    # ── 붓 ──

    def _start(self, cycle: str, seed: str):
        im = Image.new("RGB", (W, H), WALL[cycle])
        d = ImageDraw.Draw(im)
        self._sheet(d, seed)
        return im, d

    def _sheet(self, d: ImageDraw.ImageDraw, seed: str, box=(64, 46, 504, 630)):
        """왼쪽에 걸린 종이. 위에는 묶음과 뜯긴 자국."""
        x0, y0, x1, y1 = box
        d.rectangle((x0 + 7, y0 + 20, x1 + 7, y1), fill=SHADE)
        d.rectangle((x0, y0 + 14, x1, y1), fill=PAPER)
        rnd, x, points = random.Random(seed), x0, [(x0, y0 + 14)]
        while x < x1:
            points.append((x, y0 + 40 + rnd.randint(0, 9)))
            x += rnd.choice((6, 10, 17, 25))
        points += [(x1, y0 + 44), (x1, y0 + 14)]
        d.polygon(points, fill="#e9e6dd")
        d.rectangle((x0 - 8, y0, x1 + 8, y0 + 34), fill="#181611")
        for cx in (x0 + 110, x1 - 110):
            d.ellipse((cx - 7, y0 + 10, cx + 7, y0 + 24), fill=PAPER)

    def _fit(self, d, text: str, name: str, size: int, width: int, least: int = 24):
        while size > least and d.textlength(text, font=self.font(name, size)) > width:
            size -= 4
        return self.font(name, size)

    def _wrap(self, d, text: str, font, width: int, lines: int) -> list[str]:
        out, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if d.textlength(trial, font=font) <= width:
                line = trial
                continue
            if line:
                out.append(line)
            line = word
            while d.textlength(line, font=font) > width:  # 띄어쓰기 없이 긴 말
                cut = len(line) - 1
                while d.textlength(line[:cut], font=font) > width:
                    cut -= 1
                out.append(line[:cut])
                line = line[cut:]
        out.append(line)
        if len(out) > lines:
            out = out[:lines]
            out[-1] = out[-1].rstrip(" .,") + "…"
        return out

    def _stamp(self, d, x: int, y: int, n: int, r: int = 78):
        colour = RED if n == 0 else GREY
        d.ellipse((x - r, y - r, x + r, y + r), outline=colour, width=7)
        f = self._fit(d, str(n), "num", 104, int(r * 1.35))
        d.text((x, y - 10), str(n), font=f, fill=colour, anchor="mm")
        d.text((x, y + r - 24), "번", font=self.font("body", 22), fill=colour, anchor="mm")

    def _foot(self, d, cycle: str, text: str = "가는 날이 장날 · 출처 GenRank.com"):
        if self.sample:
            text = "견본 데이터 — 실제 데이터 아님"
        d.text((560, 578), text, font=self.font("body", 25), fill=ON_WALL[cycle], anchor="ls")

    def _save(self, im: Image.Image, name: str):
        """저장이 그리기보다 오래 걸려 여러 가닥으로 나눈다. 메모리가 넘치지 않게 서른 장까지만 쌓아 둔다."""
        self.waiting.append(self.pool.submit(self._write, im, name))
        if len(self.waiting) > 30:
            self.waiting.popleft().result()

    def finish(self):
        while self.waiting:
            self.waiting.popleft().result()
        self.pool.shutdown()

    def _write(self, im: Image.Image, name: str):
        # 색이 몇 가지뿐인 그림이라 팔레트로 줄이면 한 장에 십몇 KB
        im.quantize(colors=64, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(self.out / name, optimize=True)

    def icon(self, path: Path, size: int):
        """홈 화면 아이콘. static/icon.svg와 같은 그림."""
        im = Image.new("RGB", (512, 512), WALL["4-9"])
        d = ImageDraw.Draw(im)
        d.rectangle((104, 120, 408, 464), fill=PAPER)
        d.rectangle((80, 64, 432, 136), fill="#181611")
        for x in (176, 312):
            d.rectangle((x, 88, x + 24, 112), fill=WALL["4-9"])
        d.text((256, 302), "0", font=self.font("num", 300), fill=RED, anchor="mm")
        im.resize((size, size), Image.Resampling.LANCZOS).save(path, optimize=True)

    # ── 페이지별 그림 ──

    def day(self, name: str, day: date, pick: dict, ink: str, cycle: str, words: str):
        im, d = self._start(cycle, str(day))
        c, on = INK[ink], ON_WALL[cycle]
        d.text((92, 126), f"{day.month}월", font=self.font("head", 34), fill=c, anchor="ls")
        d.text((476, 126), str(day.year), font=self.font("head", 34), fill=c, anchor="rs")
        d.text((284, 320), str(day.day), font=self.font("num", 350), fill=c, anchor="mm")
        d.text((284, 552), f"{WEEKDAYS[day.weekday()]}요일", font=self.font("head", 60), fill=c, anchor="ms")
        d.text((284, 604), f"{words}장 서는 날", font=self.font("body", 26), fill=c, anchor="ms")
        d.text((560, 128), "AI가 안 불러도 장은 섭니다", font=self.font("body", 30), fill=on, anchor="ls")
        d.text((552, 262), pick["label"], font=self._fit(d, pick["label"], "head", 142, 590), fill=on, anchor="ls")
        f = self.font("body", 38)
        d.text((560, 330), self._wrap(d, " · ".join(m["name"] for m in pick["markets"]), f, 590, 1)[0], font=f, fill=on, anchor="ls")
        f = self.font("body", 32)
        for i, line in enumerate(self._wrap(d, pick["line"], f, 580, 3)):
            d.text((560, 402 + i * 46), line, font=f, fill=on, anchor="ls")
        self._foot(d, cycle)
        self._save(im, name)

    def home(self, name: str, quiet_word: str, empty: bool = False):
        im, d = self._start("4-9", "home")
        on = ON_WALL["4-9"]
        d.text((284, 236), "가는 날이", font=self.font("head", 84), fill=INK["red"], anchor="ms")
        d.text((284, 352), "장날", font=self.font("head", 132), fill=INK["red"], anchor="ms")
        if not empty:
            self._stamp(d, 284, 478, 0)
        d.text((556, 206), "AI가 안 불러도,", font=self.font("head", 78), fill=on, anchor="ls")
        d.text((556, 308), "장은 섭니다", font=self.font("head", 78), fill=on, anchor="ls")
        f = self.font("body", 33)
        for i, line in enumerate(("오늘 전국에 서는 5일장을" if empty else f"AI가 {quiet_word} 고을,", "" if empty else "그날 서는 5일장을", "하루 한 장씩 뜯어 보는 일력")):
            d.text((560, 388 + i * 48), line, font=f, fill=on, anchor="ls")
        self._foot(d, "4-9")
        self._save(im, name)

    def town(self, name: str, label: str, called: int, day_words: str, cycle: str, fixed: bool):
        im, d = self._start(cycle, name)
        on = ON_WALL[cycle]
        d.text((284, 158), "AI가 부른 횟수", font=self.font("body", 32), fill=INK["black"], anchor="ms")
        colour = RED if called == 0 else INK["black"]
        d.text((284, 356), str(called), font=self._fit(d, str(called), "num", 330, 380), fill=colour, anchor="mm")
        d.text((284, 576), "번", font=self.font("head", 64), fill=colour, anchor="ms")
        d.text((552, 236), label, font=self._fit(d, label, "head", 168, 600), fill=on, anchor="ls")
        big = self.font("head", 62)
        if fixed:
            d.text((558, 338), "그래도 장은 섭니다" if called == 0 else "장은 섭니다", font=big, fill=on, anchor="ls")
            f = self.font("body", 42)
            for i, line in enumerate(self._wrap(d, f"장날 {day_words}", f, 590, 3)):
                d.text((560, 416 + i * 54), line, font=f, fill=on, anchor="ls")
        else:
            d.text((558, 338), "날마다 여는 시장", font=big, fill=on, anchor="ls")
        self._foot(d, cycle)
        self._save(im, name)

    def cycle(self, name: str, words: str, n: int, key: str):
        im, d = self._start(key, name)
        on = ON_WALL[key]
        first, second = words.removesuffix("일").split("·")
        d.text((284, 236), first, font=self.font("num", 190), fill=INK["black"], anchor="mm")
        d.text((284, 442), second, font=self.font("num", 190), fill=INK["red"], anchor="mm")
        d.text((284, 594), "끝자리가 이런 날", font=self.font("body", 28), fill=INK["black"], anchor="ms")
        d.text((552, 262), f"{words}장", font=self._fit(d, f"{words}장", "head", 130, 600), fill=on, anchor="ls")
        d.text((558, 372), f"전국 {n}곳", font=self.font("head", 76), fill=on, anchor="ls")
        d.text((560, 446), "AI가 부른 횟수를 함께 적었습니다", font=self.font("body", 34), fill=on, anchor="ls")
        self._foot(d, key)
        self._save(im, name)

    def name(self, name: str, text: str, n: int, tail: str, cycle: str):
        """불린 이름. '에버랜드 11번 → 용인 장날 5·10일'"""
        im, d = self._start(cycle, name)
        on = ON_WALL[cycle]
        d.text((284, 158), "AI가 부른 횟수", font=self.font("body", 32), fill=INK["black"], anchor="ms")
        d.text((284, 356), str(n), font=self._fit(d, str(n), "num", 330, 380), fill=INK["black"], anchor="mm")
        d.text((284, 576), "번", font=self.font("head", 64), fill=INK["black"], anchor="ms")
        f = self.font("body", 66 if len(text) < 14 else 50)
        lines = self._wrap(d, text, f, 590, 3)
        for i, line in enumerate(lines):
            d.text((560, 190 + i * 80), line, font=f, fill=on, anchor="ls")
        y = 190 + len(lines) * 80 + 26
        d.text((558, y), "그 옆에도 장은 섭니다", font=self.font("head", 52), fill=on, anchor="ls")
        f = self.font("body", 38)
        for i, line in enumerate(self._wrap(d, tail, f, 590, 2)):
            d.text((560, y + 62 + i * 48), line, font=f, fill=on, anchor="ls")
        self._foot(d, cycle)
        self._save(im, name)

    def meet(self, name: str, call: str, words: str, address: str, cycle: str):
        """약속장. 반씩 나눠 가진 일력."""
        im, d = self._start(cycle, name)
        on = ON_WALL[cycle]
        d.text((284, 200), "둘이", font=self.font("head", 96), fill=INK["red"], anchor="ms")
        d.text((284, 356), words.removesuffix("일"), font=self._fit(d, words.removesuffix("일"), "head", 150, 400), fill=INK["black"], anchor="mm")
        d.text((284, 552), "일에 서는 장", font=self.font("head", 52), fill=INK["black"], anchor="ms")
        for y in range(92, 600, 22):  # 가운데 절취선
            d.line((284, y, 284, y + 9), fill="#c9c4b6", width=3)
        d.text((560, 128), "이 장날, 같이 갈래요?", font=self.font("body", 36), fill=on, anchor="ls")
        f = self._fit(d, call, "head", 96, 600, 52)
        for i, line in enumerate(self._wrap(d, call, f, 600, 2)):
            d.text((552, 250 + i * 104), line, font=f, fill=on, anchor="ls")
        f = self.font("body", 32)
        for i, line in enumerate(self._wrap(d, f"시장 입구에서 만나요. {address}", f, 580, 3)):
            d.text((560, 410 + i * 46), line, font=f, fill=on, anchor="ls")
        self._foot(d, cycle)
        self._save(im, name)

    def question(self, name: str, text: str, n: int, cycle: str, what: str = "불린 고을", unit: str = "곳"):
        im, d = self._start(cycle, name)
        on = ON_WALL[cycle]
        d.text((284, 158), what, font=self.font("body", 32), fill=INK["black"], anchor="ms")
        d.text((284, 356), str(n), font=self._fit(d, str(n), "num", 330, 380), fill=INK["black"], anchor="mm")
        d.text((284, 576), unit, font=self.font("head", 64), fill=INK["black"], anchor="ms")
        f = self.font("body", 58)
        lines = self._wrap(d, text, f, 590, 5)
        for i, line in enumerate(lines):
            d.text((560, 196 + i * 78), line, font=f, fill=on, anchor="ls")
        self._foot(d, cycle)
        self._save(im, name)

    def unnamed(self, name: str, n: int, total: int, word: str):
        im, d = self._start("2-7", name)
        on = ON_WALL["2-7"]
        d.text((284, 158), f"시·군 {total}곳 가운데", font=self.font("body", 32), fill=INK["black"], anchor="ms")
        d.text((284, 356), str(n), font=self._fit(d, str(n), "num", 330, 380), fill=RED, anchor="mm")
        d.text((284, 576), "곳", font=self.font("head", 64), fill=RED, anchor="ms")
        when, _, rest = word.partition("에 ")
        d.text((552, 226), f"{when}에", font=self._fit(d, f"{when}에", "head", 92, 600), fill=on, anchor="ls")
        d.text((552, 336), rest, font=self._fit(d, rest, "head", 92, 600), fill=on, anchor="ls")
        d.text((552, 446), "고을", font=self.font("head", 92), fill=on, anchor="ls")
        self._foot(d, "2-7")
        self._save(im, name)
