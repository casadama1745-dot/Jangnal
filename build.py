"""data/ 안의 파일로 docs/ 사이트를 만든다. 키도 네트워크도 필요 없다.

    python build.py                                   site.config.json의 주소로
    python build.py --url https://아이디.github.io/저장소/   주소를 저장하고
    python build.py --video https://youtu.be/...        시연 영상 주소를 README에 넣고
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

from jangnal import readme
from jangnal.site import OUT, Site

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "site.config.json"


def config() -> dict:
    """주소는 site.config.json, 비어 있으면 GitHub Actions가 알려 주는 저장소 이름으로 정한다."""
    c = json.loads(CONFIG.read_text(encoding="utf-8"))
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if repo and "/" in repo:
        owner, name = repo.split("/", 1)
        own_page = name.lower() == f"{owner.lower()}.github.io"
        c["base_url"] = c.get("base_url") or f"https://{owner.lower()}.github.io/" + ("" if own_page else f"{name}/")
        c["repo_url"] = c.get("repo_url") or f"https://github.com/{repo}"
    return c


def build(today: date | None = None) -> Site:
    c, start = config(), time.monotonic()
    site = Site(base_url=c.get("base_url", ""), repo_url=c.get("repo_url", ""), today=today, note=c.get("note", ""))
    site.build()
    readme.refresh(site, ROOT / "README.md", c.get("video_url", ""))
    kind = "견본 데이터" if site.g["sample"] else f"{site.g['week_start']} 주 측정"
    print(f"  {OUT.name}/ 에 {len(site.pages)}쪽을 만들었습니다 ({kind}, {time.monotonic() - start:.0f}초)")
    if not site.base_url:
        print("  주소가 비어 있어 canonical과 sitemap.xml을 뺐습니다. 배포할 주소를 정하면: python build.py --url <주소>")
    return site


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", help="배포할 주소. site.config.json에 저장한다")
    ap.add_argument("--repo", help="저장소 주소. 화면 아래 '소스 코드' 링크에 쓴다")
    ap.add_argument("--video", help="시연 영상 주소. README에 쓴다")
    args = ap.parse_args()
    if args.url or args.repo or args.video:
        c = json.loads(CONFIG.read_text(encoding="utf-8"))
        if args.url:
            if not args.url.startswith("https://"):
                print("주소는 https:// 로 시작해야 합니다")
                return 2
            c["base_url"] = args.url.rstrip("/") + "/"
        if args.repo:
            c["repo_url"] = args.repo.rstrip("/")
        if args.video:
            c["video_url"] = args.video
        CONFIG.write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main())
