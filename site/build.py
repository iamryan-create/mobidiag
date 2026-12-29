"""Builds the site: build.py RELEASES_JSON OUT

RELEASES_JSON is the answer of api.github.com/repos/iamryan-create/mobidiag/releases, so the downloads are always the newest.
Each file of pages/ starts with "title:" and "description:" lines, then an empty line and its HTML.
"""

import json
import re
import shutil
import sys
from datetime import datetime
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
URL = "https://iamryan-create.github.io/mobidiag/"
NAMES = {"index": "Home", "desktop": "Desktop", "android": "Android", "tools": "Online tests", "help": "Help"}
#: The file each button downloads: how its tag starts, and how its name ends.
FILES = {
    "windows": ("v", "-windows-x64-setup.exe"),
    "zip": ("v", "-windows-x64.zip"),
    "linux": ("v", "-x86_64.AppImage"),
    "apk": ("android-v", ".apk"),
}


def downloads(releases: list[dict]) -> dict[str, str]:
    values = {}
    for name, (tag, end) in FILES.items():
        wanted = re.compile(re.escape(tag) + r"\d+(\.\d+)*")
        newest = next(r for r in releases if not r["prerelease"] and not r["draft"] and wanted.fullmatch(r["tag_name"]))
        file = next(a for a in newest["assets"] if a["name"].endswith(end))
        day = datetime.fromisoformat(newest["published_at"].replace("Z", "+00:00"))
        values |= {
            f"{name}.url": file["browser_download_url"],
            f"{name}.file": file["name"],
            f"{name}.size": f"{file['size'] / 1e6:.{0 if file['size'] > 1e7 else 1}f} MB",
            f"{name}.sha": (file.get("digest") or "").removeprefix("sha256:"),
            f"{name}.version": newest["tag_name"].removeprefix(tag),
            f"{name}.date": f"{day.day} {day:%B %Y}",
            f"{name}.notes": newest["html_url"],
        }
    return values


def build(releases: Path, out: Path) -> None:
    values = downloads(json.loads(releases.read_text()))
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(HERE / "static", out)
    shutil.copy(ROOT / "src/mobidiag/ui/mobidiag.svg", out / "icon.svg")
    shutil.copy(ROOT / "src/mobidiag/ui/fonts/OFL.txt", out / "instrument-sans-licence.txt")
    images = ROOT / "fastlane/metadata/android/en-US/images"
    shutil.copy(images / "icon.png", out / "icon.png")
    shutil.copytree(images / "phoneScreenshots", out / "android")
    shutil.copytree(ROOT / "docs", out / "desktop", ignore=lambda _, names: [n for n in names if not n.endswith(".webp")])
    frame = (HERE / "frame.html").read_text()
    for page in sorted((HERE / "pages").glob("*.html")):
        head, body = page.read_text().split("\n\n", 1)
        fields = dict(line.split(": ", 1) for line in head.splitlines())
        file = "" if page.stem == "index" else page.name
        links = "".join(
            f'<a href="{name}.html"{" aria-current=page" if name == page.stem else ""}>{escape(text)}</a>'
            for name, text in NAMES.items()
            if name != "index"
        )
        text = frame.replace("{{body}}", body).replace("{{links}}", links).replace("{{page}}", page.stem)
        for name, value in {**fields, **values, "address": URL + file}.items():
            text = text.replace("{{" + name + "}}", escape(value))
        if missing := re.findall(r"{{[^}]*}}", text):
            raise SystemExit(f"{page.name}: nothing to put in {missing}")
        (out / page.name).write_text(text)
    (out / "sitemap.txt").write_text(URL + "\n" + "".join(f"{URL}{name}.html\n" for name in NAMES if name != "index"))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
