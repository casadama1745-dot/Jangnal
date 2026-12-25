"""글꼴을 이 사이트에 쓰는 글자만 남겨 작게 자른다. 글꼴이나 시장 이름이 바뀔 때만 돌린다.

    pip install fonttools brotli
    python tools/make_fonts.py <원본 TTF 폴더>

원본(모두 SIL Open Font License 1.1, github.com/google/fonts):
  Hahmlet.ttf(가변), BlackHanSans.ttf, IBMPlexSansKR-Regular.ttf, IBMPlexSansKR-Bold.ttf, NanumPen.ttf

Plex와 Nanum은 예약된 이름이라, 잘라 낸 글꼴에는 쓸 수 없다. 그래서 JangnalSans, JangnalPen으로 이름을 바꾼다.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jangnal.goeul import load  # noqa: E402

WEB = ROOT / "static" / "fonts"
OG = ROOT / "assets" / "og-fonts"
LATIN = "".join(map(chr, range(0x20, 0x7F)))
MARKS = "·…–—‘’“”「」〈〉《》→←↑↓×÷±°′″℃%‰№※★☆○●◎△▲▽▼□■◇◆①②③④⑤⑥⑦⑧⑨⑩㎞㎡₩，。、~∼"
COMMON = "".join(c for c in map(chr, range(0xAC00, 0xD7A4)) if len(c.encode("euc-kr", "ignore")) == 2)  # 완성형 2,350자. 나머지는 기기 글꼴로


def market_names() -> list[str]:
    markets = json.loads((ROOT / "data" / "markets.json").read_text(encoding="utf-8"))["markets"]
    return [m["name"] for m in markets if m["days"]]


def pen_text() -> str:
    """손글씨로 적는 말: 고을과 장 이름, 약속한 때와 곳."""
    return "".join(market_names()) + "".join(t.label for t in load().values()) + "둘이 월 일 오전 오후 낮 시 시장 입구 주차장에서 장"


def own_text() -> str:
    """이 사이트가 스스로 쓰는 글자: 고을, 시장, 틀에 적힌 말. 지금 데이터에 나온 이름과 질문도 넣어, 큰 나머지 조각을 덜 받게 한다."""
    out = [(ROOT / "data" / "goeul.txt").read_text(encoding="utf-8"), *market_names()]
    data = json.loads((ROOT / "data" / "genrank.json").read_text(encoding="utf-8"))
    out += [x["name"] for x in data["names"]] + [q["text"] for q in data["questions"]]
    for p in [*(ROOT / "templates").glob("*.html"), *(ROOT / "static").glob("*.js"), *(ROOT / "jangnal").glob("*.py")]:
        out.append(p.read_text(encoding="utf-8"))
    return "".join(out)


def cut(font: TTFont, text: str, path: Path, flavor: str | None = "woff2") -> int:
    opt = subset.Options()
    opt.flavor = flavor
    opt.layout_features = ["kern", "liga", "tnum", "ccmp", "locl", "mark", "mkmk"]
    opt.hinting = False
    opt.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    opt.notdef_outline = True
    s = subset.Subsetter(opt)
    s.populate(text=text)
    s.subset(font)
    path.parent.mkdir(parents=True, exist_ok=True)
    subset.save_font(font, str(path), opt)
    return path.stat().st_size


def renamed(font: TTFont, family: str) -> TTFont:
    for r in list(font["name"].names):
        if r.nameID in (1, 4, 16):
            r.string = family
        elif r.nameID in (3, 6):
            r.string = family.replace(" ", "")
    return font


def ranges(text: str) -> str:
    codes = sorted({ord(c) for c in text})
    parts, start, prev = [], codes[0], codes[0]
    for c in codes[1:] + [None]:
        if c is not None and c == prev + 1:
            prev = c
            continue
        parts.append(f"U+{start:X}" if start == prev else f"U+{start:X}-{prev:X}")
        start = prev = c
    return ",".join(parts)


def main() -> None:
    src = Path(sys.argv[1])
    own = own_text()
    hangul = Counter(re.findall(r"[가-힣]", own))
    names = "".join(sorted(set(re.findall(r"[가-힣]", own)) & set(COMMON)))
    css = ["/* tools/make_fonts.py가 만든 파일. 글꼴은 모두 SIL Open Font License 1.1 (static/fonts/OFL.txt) */"]

    def face(family, file, weight, rng=None):
        css.append(f"@font-face{{font-family:{family};src:url(fonts/{file}) format('woff2');font-weight:{weight};font-display:swap"
                   + (f";unicode-range:{rng}" if rng else "") + "}")

    # 고을 이름과 제목: 굵기가 이어지는 가변 글꼴. '안 불린 이름일수록 진하게'에 쓴다
    head = names + LATIN + MARKS
    print("Hahmlet", cut(TTFont(src / "Hahmlet.ttf"), head, WEB / "hahmlet.woff2"))
    face("Hahmlet", "hahmlet.woff2", "100 900", ranges(head))
    rest = "".join(c for c in COMMON if c not in names)  # 질문 원문처럼 미리 알 수 없는 글자. 쓰일 때만 내려간다
    print("Hahmlet 나머지", cut(TTFont(src / "Hahmlet.ttf"), rest, WEB / "hahmlet-rest.woff2"))
    face("Hahmlet", "hahmlet-rest.woff2", "100 900", ranges(rest))

    # 일력 숫자
    print("BlackHanSans", cut(TTFont(src / "BlackHanSans.ttf"), "0123456789", WEB / "numeral.woff2"))
    face("Numeral", "numeral.woff2", "400")

    # 손글씨 쪽지
    pen = "".join(sorted(set(re.findall(r"[가-힣]", pen_text())))) + LATIN
    print("pen", cut(renamed(TTFont(src / "NanumPen.ttf"), "Jangnal Pen"), pen, WEB / "pen.woff2"))
    face("JangnalPen", "pen.woff2", "400", ranges(pen))

    # 본문: 자주 쓰는 글자부터 나눠 담아 필요한 조각만 내려가게 한다
    order = [c for c, _ in hangul.most_common() if c in COMMON] + [c for c in COMMON if c not in hangul]
    slices = [LATIN + MARKS + "".join(order[:420]), "".join(order[420:1000]), "".join(order[1000:1650]), "".join(order[1650:])]
    for weight, name in ((400, "Regular"), (700, "Bold")):
        for i, text in enumerate(slices):
            file = f"sans-{weight}-{i}.woff2"
            print(file, cut(renamed(TTFont(src / f"IBMPlexSansKR-{name}.ttf"), "Jangnal Sans"), text, WEB / file))
            face("JangnalSans", file, weight, ranges(text))
    (ROOT / "static" / "fonts.css").write_text("\n".join(css) + "\n", encoding="utf-8", newline="\n")

    # 공유 그림(Pillow)용 TTF
    heavy = instancer.instantiateVariableFont(TTFont(src / "Hahmlet.ttf"), {"wght": 900})
    print("og/head", cut(heavy, head, OG / "head.ttf", None))
    print("og/num", cut(TTFont(src / "BlackHanSans.ttf"), "0123456789", OG / "num.ttf", None))
    print("og/body", cut(renamed(TTFont(src / "IBMPlexSansKR-Bold.ttf"), "Jangnal Sans"), LATIN + MARKS + COMMON, OG / "body.ttf", None))


if __name__ == "__main__":
    main()
