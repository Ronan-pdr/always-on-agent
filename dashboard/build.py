#!/usr/bin/env python3
"""Inline ops/latest.json into the dashboard's seed block and write dist/index.html.

Usage: python3 dashboard/build.py [--update-src] [--data PATH]
  --update-src  also refresh the seed block inside dashboard/index.html
  --data PATH   inline another report (e.g. a local sample) instead of ops/latest.json
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = HERE / "index.html"
DATA = ROOT / "ops" / "latest.json"
OUT = HERE / "dist" / "index.html"

SEED_RE = re.compile(r'(<script type="application/json" id="seed">)(.*?)(</script>)', re.S)


def inline(html: str, data: dict) -> str:
    # Escape "</" so the JSON can never close the script element early.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    new, n = SEED_RE.subn(lambda m: m.group(1) + payload + m.group(3), html, count=1)
    if n != 1:
        sys.exit("build.py: seed block not found in dashboard/index.html")
    return new


def main() -> None:
    src = pathlib.Path(sys.argv[sys.argv.index("--data") + 1]) if "--data" in sys.argv else DATA
    data = json.loads(src.read_text(encoding="utf-8"))
    if not isinstance(data.get("incidents"), list):
        sys.exit("build.py: ops/latest.json has no incidents array")
    html = inline(SRC.read_text(encoding="utf-8"), data)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    if "--update-src" in sys.argv and src == DATA:
        SRC.write_text(html, encoding="utf-8")
    run = data.get("run", {})
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB) from run {run.get('id')} as of {run.get('as_of')}")


if __name__ == "__main__":
    main()
