"""Builds the site: python3 site/build.py RELEASES_JSON OUT

RELEASES_JSON is the answer of api.github.com/repos/iamryan-create/mobidiag/releases, so downloads and changelog are always the
newest. Needs only Python. Each file of pages/ starts with "title:" and "description:" lines, then an empty line and its HTML, in
which these are replaced:

{{windows.url}}                     a value about a download, see FILES
{{icon cpu}}                        an icon of the app
{{crop NAME X Y W H What it shows}} a part of static/screens/NAME.webp, in points of the app's window (1200 wide)
{{crop NAME X Y W H / NARROW X Y W H What it shows}}   the same, with another part for phones (from a window 900 wide)
{{shot NAME / NARROW X Y W H What it shows}}           the whole screen, and a part of another for phones
"""

import hashlib
import json
import re
import shutil
import sys
from datetime import datetime
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
ART = ROOT / "src/mobidiag/art"
REPO = "https://github.com/iamryan-create/mobidiag"
URL = "https://iamryan-create.github.io/mobidiag/"
NAV = {"desktop": "Desktop", "controllers": "Controllers", "android": "Android", "changelog": "Changelog", "help": "Help"}
#: The file each button downloads: how its tag starts, and how its name ends.
FILES = {
    "windows": ("v", "-windows-x64-setup.exe"),
    "zip": ("v", "-windows-x64.zip"),
    "linux": ("v", "-x86_64.AppImage"),
    "apk": ("android-v", ".apk"),
}


def stable(releases: list[dict], start: str) -> list[dict]:
    wanted = re.compile(re.escape(start) + r"\d+(\.\d+)*")
    return [r for r in releases if not r["prerelease"] and not r["draft"] and wanted.fullmatch(r["tag_name"])]


def day_of(release: dict) -> str:
    day = datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
    return f"{day.day} {day:%B %Y}"


def downloads(releases: list[dict]) -> dict[str, str]:
    values = {}
    for name, (tag, end) in FILES.items():
        newest = stable(releases, tag)[0]
        file = next(a for a in newest["assets"] if a["name"].endswith(end))
        values |= {
            f"{name}.url": file["browser_download_url"],
            f"{name}.size": f"{file['size'] / 1e6:.{0 if file['size'] > 1e7 else 1}f} MB",
            f"{name}.sha": (file.get("digest") or "").removeprefix("sha256:"),
            f"{name}.version": newest["tag_name"].removeprefix(tag),
            f"{name}.date": day_of(newest),
        }
    return values


def markdown(text: str) -> str:
    """As much of Markdown as the notes of a release use."""
    out, items = [], []

    def inline(line: str) -> str:
        line = escape(line, quote=False)
        line = re.sub(r"`([^`]+)`", r"<code>\1</code>", line)
        line = re.sub(r"\[([^\]]+)\]\((https://[^)\s\"]+)\)", r'<a href="\2">\1</a>', line)
        line = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", line)
        return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", line)

    def close() -> None:
        if items:
            out.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")
            items.clear()

    # How to install is on the page of the downloads.
    text = re.sub(r"(?ms)^## Install.*?(?=^## |\Z)", "", text.replace("\r", ""))
    for block in re.sub(r"(?ms)^```.*?^```", "", text).splitlines():
        line = block.strip()
        if line.startswith(("- ", "* ")):
            items.append(inline(line[2:]))
            continue
        close()
        if line and not line.startswith("#"):
            out.append(f"<p>{inline(line)}</p>")
    close()
    return "".join(out)


def changelog(releases: list[dict]) -> str:
    entries = []
    found = stable(releases, "v") + stable(releases, "android-v")
    for release in sorted(found, key=lambda r: r["published_at"], reverse=True):
        tag = release["tag_name"]
        android = tag.startswith("android-")
        own = HERE / "notes" / f"{tag}.html"  # written by hand, where the text of the release is not made for this page
        body = own.read_text() if own.exists() else markdown(release["body"] or "")
        version = tag.removeprefix("android-").removeprefix("v")
        name = "Android" if android else "Desktop"
        entries.append(
            f'<article class="release" id="{tag}"><header><p class="kind">{name}</p><h2>{version}</h2><p>{day_of(release)}</p>'
            f'<a href="{escape(release["html_url"])}">Files on GitHub</a></header><div class="prose">{body}</div></article>'
        )
    return "\n".join(entries)


def credits() -> str:
    parts = []
    for kind, title in (("controllers", "Controllers"), ("consoles", "Consoles"), ("phones", "Phones")):
        rows = []
        for credit in json.loads((ART / kind / "credits.json").read_text()).values():
            if credit.get("file", "yes") and credit.get("source"):
                where = "https://commons.wikimedia.org/wiki/File:" + credit["source"].replace(" ", "_").replace('"', "%22")
                rows.append(f'<li><a href="{escape(where)}">{escape(credit["source"])}</a>'
                            f'<span>{escape(credit["author"])}, {escape(credit["licence"])}</span></li>')
        parts.append(f"<h2>{title}</h2><ul class='credits'>{''.join(rows)}</ul>")
    return "".join(parts)


def tones() -> str:
    rows = []
    for tone in json.loads((HERE / "sounds.json").read_text()):
        bars = "".join(f'<i style="--v:{max(4, peak)}"></i>' for peak in tone["peaks"])
        rows.append(
            f'<li><button type="button" class="tone" data-file="sounds/{tone["file"]}" aria-pressed="false"><span class="tone-play"></span>'
            f'<span class="tone-name">{escape(tone["title"])}<small>{escape(tone["author"])} · {tone["style"]}</small></span>'
            f'<span class="wave" aria-hidden="true">{bars}</span><span class="tone-time">0:{tone["seconds"]:02}</span></button></li>'
        )
    return "".join(rows)


def swatches() -> str:
    """The colours of the interface, from the app itself. "phone" has none of its own."""
    found = re.findall(r'^    "(\w+)": \("([^"]+)", "(#\w+)"', (ROOT / "src/mobidiag/ui/backend.py").read_text(), re.MULTILINE)
    return "".join(
        f'<button type="button" data-colour="{name}" aria-label="{text}" aria-pressed="{str(name == "mono").lower()}" style="--c:{shade}"></button>'
        for name, text, shade in found
        if name != "phone"
    )


def icon(name: str) -> str:
    svg = (ROOT / f"src/mobidiag/ui/icons/{name}.svg").read_text()
    svg = re.sub(r"<!--.*?-->|\sclass=\"[^\"]*\"", "", svg, flags=re.DOTALL)
    return re.sub(r"\s+", " ", svg).strip().replace("<svg ", '<svg class="icon" aria-hidden="true" ', 1)


def size(picture: Path) -> tuple[int, int]:
    """Width and height of a WebP file, from its first bytes."""
    head = picture.read_bytes()[:30]
    if head[12:16] == b"VP8X":
        return 1 + int.from_bytes(head[24:27], "little"), 1 + int.from_bytes(head[27:30], "little")
    if head[12:16] == b"VP8L":
        bits = int.from_bytes(head[21:25], "little")
        return 1 + (bits & 0x3FFF), 1 + (bits >> 14 & 0x3FFF)
    return int.from_bytes(head[26:28], "little") & 0x3FFF, int.from_bytes(head[28:30], "little") & 0x3FFF


def measured(text: str, out: Path) -> str:
    """Gives every picture its size. Without it a picture has no height until it arrives, and one that is cut
    by its frame can then lie outside of it: Firefox takes that for a picture out of sight and never loads it."""

    def one(match: re.Match) -> str:
        tag, name = match.group(), match[1]
        return tag if " width=" in tag else tag[:-1] + ' width="{}" height="{}">'.format(*size(out / name))

    return re.sub(r'<(?:img|source)\b[^>]*?\bsrc(?:set)?="([\w/-]+\.webp)"[^>]*>', one, text)


def crop(match: re.Match) -> str:
    name, x, y, width, height, second, text = match.groups()
    image = f'<img src="screens/{name}.webp" alt="{escape(text)}" loading="lazy" decoding="async">'
    kind, more = "crop", ""
    if second:
        name, *places = second.split()
        kind, more = "crop two", "".join(f";--m{letter}:{place}" for letter, place in zip("xywh", places))
        image = f'<picture><source media="(max-width: 900px)" srcset="screens/{name}.webp">{image}</picture>'
    return f'<span class="{kind}" style="--x:{x};--y:{y};--w:{width};--h:{height}{more}">{image}</span>'


def shot(match: re.Match) -> str:
    name, second, text = match.groups()
    image = (
        f'<img src="screens/{name}-small.webp" srcset="screens/{name}-small.webp 1200w, screens/{name}.webp 2400w" '
        f'sizes="(max-width: 1280px) 94vw, 1240px" width="1200" height="800" alt="{escape(text)}" loading="lazy" decoding="async">'
    )
    narrow, *places = second.split()
    style = ";".join(f"--m{letter}:{place}" for letter, place in zip("xywh", places))
    source = f'<source media="(max-width: 900px)" srcset="screens/{narrow}.webp">'
    return f'<span class="window two" style="{style}"><picture>{source}{image}</picture></span>'


def build(releases_file: Path, out: Path) -> None:
    releases = json.loads(releases_file.read_text())
    values = downloads(releases)
    sounds = [json.loads((ROOT / f"src/mobidiag/data/{name}.json").read_text()) for name in ("music", "ringtones")]
    values["sounds"] = str(sum(len(s) for s in sounds))
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(HERE / "static", out)
    shutil.copy(ROOT / "src/mobidiag/ui/mobidiag.svg", out / "icon.svg")
    shutil.copy(ROOT / "src/mobidiag/ui/fonts/OFL.txt", out / "instrument-sans-licence.txt")
    shutil.copy(ROOT / "fastlane/metadata/android/en-US/images/icon.png", out / "icon.png")
    (out / "photos").mkdir()
    for photo in (ART / "controllers").glob("*.webp"):
        shutil.copy(photo, out / "photos")
    raw = {"changelog": changelog(releases), "credits": credits(), "tones": tones(), "swatches": swatches()}
    files = {n: {"url": values[f"{n}.url"], "size": values[f"{n}.size"], "version": values[f"{n}.version"]} for n in FILES}
    raw["files"] = json.dumps(files)
    raw["pad"] = (HERE / "steam-controller.json").read_text().strip()
    # A new address for each new version, so that no browser keeps an old one.
    for name in ("style.css", "site.js"):
        raw[name] = f"{name}?{hashlib.sha256((HERE / 'static' / name).read_bytes()).hexdigest()[:8]}"
    frame = (HERE / "frame.html").read_text()
    pages = sorted((HERE / "pages").glob("*.html"))
    for page in pages:
        head, body = page.read_text().split("\n\n", 1)
        fields = dict(line.split(": ", 1) for line in head.splitlines())
        links = "".join(
            f'<a href="{name}.html"{" aria-current=page" if name == page.stem else ""}>{text}</a>' for name, text in NAV.items()
        )
        text = frame.replace("{{body}}", body).replace("{{links}}", links).replace("{{page}}", page.stem)
        address = URL + ("" if page.stem == "index" else page.name)
        for name, value in {**fields, **values, "address": address}.items():
            text = text.replace("{{" + name + "}}", escape(value))
        # The page of what is missing answers for every address, however deep.
        text = text.replace("{{base}}", '<base href="/mobidiag/">\n' if page.stem == "404" else "")
        for name, value in raw.items():
            text = text.replace("{{" + name + "}}", value)
        text = re.sub(r"{{icon ([\w-]+)}}", lambda m: icon(m[1]), text)
        text = re.sub(r"{{crop (\S+) (\d+) (\d+) (\d+) (\d+)(?: / (\S+ \d+ \d+ \d+ \d+))? ([^}]+)}}", crop, text)
        text = re.sub(r"{{shot (\S+) / (\S+ \d+ \d+ \d+ \d+) ([^}]+)}}", shot, text)
        if missing := re.findall(r"{{[^}]*}}", text):
            raise SystemExit(f"{page.name}: nothing to put in {missing}")
        (out / page.name).write_text(measured(text, out))
    listed = [URL if p.stem == "index" else URL + p.name for p in pages if p.stem != "404"]
    entries = "".join(f"<url><loc>{address}</loc></url>" for address in listed)
    (out / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>\n'
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
