"""Download the Census 2011 PCA town/village/ward workbooks from the Census NADA catalogue.

    python src/fetch_census.py                 # all 640 districts
    python src/fetch_census.py 06 09           # only these 2011 state codes

Builds data/census_index.tsv (catalog id, download URL, title) the first time, by reading the
catalogue pages for ids 6192-6831, which are the PCA TV entries for all 640 districts.
"""
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "data" / "census_index.tsv"
OUT = ROOT / "data" / "census_pca_tv"
IDS = range(6192, 6832)
HREF = re.compile(r'href="([^"]*/download/\d+/DDW_PCA\d+_2011[^"]*)"')
TITLE = re.compile(r"<title>([^<]*)</title>")


def get(url: str, tries: int = 3) -> bytes:
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))
    raise RuntimeError(url)


def scan(cid: int) -> str | None:
    html = get(f"https://censusindia.gov.in/nada/index.php/catalog/{cid}").decode("utf8", "replace")
    m, t = HREF.search(html), TITLE.search(html)
    return f"{cid}\t{m.group(1)}\t{t.group(1) if t else ''}" if m else None


def build_index() -> list[str]:
    if INDEX.exists():
        return [l for l in INDEX.read_text().splitlines() if l.strip()]
    with ThreadPoolExecutor(10) as ex:
        rows = [r for r in ex.map(scan, IDS) if r]
    INDEX.write_text("\n".join(sorted(rows)) + "\n")
    return rows


def main(state_codes: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = build_index()
    todo = []
    for row in rows:
        url = row.split("\t")[1]
        name = urllib.parse.unquote(url.rsplit("/", 1)[1])
        if state_codes and not any(name.startswith(f"DDW_PCA{ss}") for ss in state_codes):
            continue
        if not (OUT / name).exists():
            todo.append((url, OUT / name))
    print(f"{len(rows)} catalogue entries, {len(todo)} workbooks to download")

    def grab(job):
        url, path = job
        path.write_bytes(get(url))
        return path.name

    with ThreadPoolExecutor(8) as ex:
        for i, name in enumerate(ex.map(grab, todo), 1):
            if i % 25 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)} {name}")


if __name__ == "__main__":
    main(sys.argv[1:])
