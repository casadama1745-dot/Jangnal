"""이름 찾기가 얼마나 맞는지 잰다.

AI 답변에는 정답표가 없다. 그래서 주소가 붙어 있어 어느 고을 글인지 아는 공공데이터 소개글
(축제·관광지·길·박물관)로 재 본다. 규칙표(data/goeul.txt)를 고치면 다시 돌린다.

    python tools/measure_finder.py            # 포털에서 받아서
    python tools/measure_finder.py --from 폴더  # 받아 둔 원본 JSON으로
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from jangnal.goeul import Finder, load, quote  # noqa: E402
from refresh_public import Placer, download  # noqa: E402

START = ("시작지점소재지지번주소", "시작지점도로명주소")
SITE = ("소재지지번주소", "소재지도로명주소")
SETS = {  # 이름: (포털 번호, 제목, 소개글, 주소)
    "festival": ("15013104", "축제명", ("축제내용",), SITE),
    "sight": ("15021141", "관광지명", ("관광지소개",), SITE),
    "trail": ("15017321", "길명", ("길소개", "경로정보"), START),
    "museum": ("15017323", "시설명", ("박물관미술관소개",), SITE),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="folder")
    ap.add_argument("--show", type=int, default=8, help="놓친 글을 몇 개 보여 줄까")
    args = ap.parse_args()
    towns, place = load(), Placer()
    finder = Finder(towns)
    total, named, found = 0, 0, 0
    missed, others = Counter(), defaultdict(list)
    examples = []
    for key, (pk, title, body, address) in SETS.items():
        rows = json.loads((Path(args.folder) / f"{key}.json").read_text(encoding="utf-8"))["records"] if args.folder else download(pk)
        for r in rows:
            true = place(*[r.get(a) or "" for a in address])
            if not true or towns[true].kind == "도시":
                continue
            text = f"{r[title]}. " + " ".join(r.get(b) or "" for b in body)
            hits, tidy = finder.find(text)
            got = {k for k, h in hits.items() if h.called}
            total += 1
            if towns[true].name in text:
                named += 1
                if true in got:
                    found += 1
                else:
                    missed[towns[true].label] += 1
                    examples.append((towns[true].label, text[:70]))
            for k in got - {true}:
                if towns[k].sido != towns[true].sido and towns[k].kind != "도시":
                    others[towns[k].label].append((towns[true].label, quote(tidy, hits[k].pos, 50)))
    print(f"소개글 {total}편, 제 고을 이름이 적힌 글 {named}편")
    print(f"그 가운데 찾은 글 {found}편 ({100 * found / named:.1f}%)")
    print("놓친 고을:", ", ".join(f"{k} {n}" for k, n in missed.most_common()))
    for label, text in examples[: args.show]:
        print("   ", label, "|", text)
    print(f"\n다른 시도의 고을로 잡힌 이름 {sum(map(len, others.values()))}번. 실제로 그 고을을 말한 글도 많으니 눈으로 본다:")
    for label, rows in sorted(others.items(), key=lambda x: -len(x[1]))[: args.show]:
        print("   ", label, len(rows), rows[:2])


if __name__ == "__main__":
    main()
