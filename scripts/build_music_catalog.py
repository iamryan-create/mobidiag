#!/usr/bin/env python3
"""Build src/mobidiag/data/music.json: free music and message sounds that no phone maker recorded.

Usage: build_music_catalog.py DIR

DIR keeps what is downloaded (about 2 GB). Sources: FreePD.com (its copy 0lhi/FreePD), OpenGameArt
(the copies of zuujis-cc0) and SFX Kit (wyzowl/sfx-kit). Needs git, ffmpeg and ffprobe.

Every entry is pinned to a commit and carries the SHA-256 of the file, its author and its licence.
Tracks whose author is not known are left out. "start" is where the best half minute begins.
"""

from __future__ import annotations

import array
import hashlib
import json
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, unquote

from build_ringtone_catalog import peaks

OUTPUT = Path(__file__).resolve().parent.parent / "src/mobidiag/data/music.json"
LARGEST_DOWNLOAD = 9_000_000
CLIP = 30.0
RATE = 8000

# --- FreePD --------------------------------------------------------------------------------------

FREEPD = "0lhi/FreePD"
FREEPD_STYLES = {
    "Electronic": "Electronic", "Upbeat": "Happy", "World": "World", "Romance": "Calm",
    "Comedy": "Funny", "Epic": "Epic", "Scoring": "Epic", "Horror": "Spooky",
}  # fmt: skip
FREEPD_TITLES = {
    "Funk & jazz": "A Good Bass for Gambling;Bass Meant Jazz;Compy Jazz;Flutey Jazz;Funkeriffic;Groovin;Hold on a Sec;"
    "Downtown Boogie;Sunday Dub;Funky Energy Loop;Bar Brawl;Maple Leaf Rag;The Entertainer;Frogs Legs Rag;"
    "Hillbilly Swing;Be Chillin;Gotta Keep On Movin",
    "Electronic": "Blippy Trance;Energizing;Fake It Til You Fake It;Uberpunch;A Waltz For Naseem;Drop Point;"
    "Brandenburg Concerto III, Allegro I;Sciencenet Theme;Neptunian Princess;Planeteer Reaction;"
    "Finally See The Light;Adding the Sun;I Guess What I'm Trying to Say",
    "Synthwave": "Soundtrack From the Starcourt Mall;Trip Up North",
    "Happy": "Celebration;Construction;Lukewarm Banjo;Royal Coupling;Bouchedag;Goldcrest",
    "World": "Dancing at the Inn;Jack The Lumberer;Land of Pirates;Nordic Wist;Jokull;Bleu;The Britons",
    "Calm": "Aquarium;Icicles Melting;Infinite Peace;Infinite Wonder;Mana Two - Part 1;Mana Two - Part 3;"
    "Painting Room;River Meditation;Study and Relax;The Celebrated Minuet for Piano;Wisdom in the Sun;"
    "Magical Transition;One Destination - Two Journeys;Relaxing Ballad",
    "Funny": "Improved Ice Cream Truck",
    "Epic": "Apex;Behind the Sword;One Step Closer;The Crown;Sun Up Gunned Down",
    "Spooky": "Witch Waltz;Forest Night;Dark Hallway;Murder On The Bayou;Silent Night (Unholy Night)",
}  # fmt: skip
#: Noises rather than tunes, or tunes that may belong to others.
FREEPD_SKIPPED = {
    "Alien Spaceship Atmosphere", "Footsteps in the Attic", "Space Ambience", "Cornfield Chase", "USSR",
    "Putin's Lullaby", "Bollywood Groove",
}  # fmt: skip

# --- OpenGameArt ---------------------------------------------------------------------------------

#: Collection, name of the entry, style (or "notification"), files taken.
OPENGAMEART = [
    (41, "some-simple-game-ringtones", "Chiptune", r"\.mp3$"),
    (17, "happy-chiptunes-collection", "Chiptune", r"\.ogg$"),
    (13, "chill-chiptunes-collection", "Chiptune", r"\.ogg$"),
    (11, "adventure-chiptunes-collection", "Chiptune", r"\.ogg$"),
    (28, "15-melodic-rpg-chiptunes", "Chiptune", r"\.ogg$"),
    (47, "chiptune-run-jump-duck", "Chiptune", r"\.ogg$"),
    (47, "chiptune-exploration", "Chiptune", r"\.ogg$"),
    (63, "chiptune-medieval-minstrel-dance", "Chiptune", r"\.mp3$"),
    (63, "chiptune-medieval-the-bards-tale", "Chiptune", r"\.mp3$"),
    (63, "chiptune-medieval-the-old-tower-inn", "Chiptune", r"\.mp3$"),
    (67, "8-bit-pachelbels-canon-in-d", "Chiptune", r"/pachelbelscanon\.ogg$"),
    (67, "upbeat-chiptune-theme", "Chiptune", r"\.ogg$"),
    (45, "7-pop-punk-chiptune-tracks", "Chiptune", r"\.ogg$"),
    (52, "nes-chiptune-swingshot-swing-jazz", "Chiptune", r"swing\.ogg$"),
    (52, "nes-pomp-and-circumstance-high-scoregallery", "Chiptune", r"\.ogg$"),
    (10, "8bit-action-title", "Chiptune", r"\.ogg$"),
    (10, "8-bit-disco-loop", "Chiptune", r"\.mp3$"),
    (34, "funky-victory-loop", "Funk & jazz", r"\.mp3$"),
    (23, "retro-wave-collection", "Synthwave", r"\.ogg$"),
    (16, "funk-collection", "Funk & jazz", r"\.ogg$"),
    (17, "happy-lo-fi-lofi-collection", "Lo-fi", r"\.ogg$"),
    (19, "lo-fi-and-chill-collection", "Lo-fi", r"\.ogg$"),
    (10, "8bit-action-jingle-mini-loop", "notification", r"\(Jingle\)\.ogg$"),
    (22, "racing-game-finish-jingle", "notification", r"\(Jingle\)\.ogg$"),
    (3, "cozy-puzzle-jingle-result", "notification", r"\(Jingle\)\.ogg$"),
    (7, "sci-fi-puzzle-jingle-result", "notification", r"\(Jingle\)\.ogg$"),
    (35, "glorious-victory-fanfare-nes", "notification", r"\.ogg$"),
    (61, "victory-sting", "notification", r"\.ogg$"),
    (29, "a-surprising-twist-nes-sting", "notification", r"\.ogg$"),
    (64, "game-over-short-jingle", "notification", r"\.ogg$"),
]
OPENGAMEART_TITLES = {
    "game-music1": "Game Ringtone 1", "game-music2": "Game Ringtone 2", "game-music3": "Game Ringtone 3",
    "pachelbelscanon": "Pachelbel’s Canon in 8-bit", "fasttheme": "Upbeat Chiptune", "swing": "Swingshot",
    "pomp_0": "Pomp and Circumstance in 8-bit", "NES_TheOldTowerInn_0": "The Old Tower Inn", "title_2": "8-bit Disco",
    "victory2_0": "Glorious Victory", "surprise_0": "Surprising Twist", "funky-victory-loop_0": "Funky Victory",
    "8bit_action_title_bpm150_0": "8-bit Title Screen", "Game over jingle_0": "Game Over", "Clouds": "Lo-fi Clouds",
}  # fmt: skip

# --- SFX Kit -------------------------------------------------------------------------------------

SFX = "wyzowl/sfx-kit"
SFX_FILES = r"sounds/(notifications/notification-(alert|attention|message|success)-|tones/tone-ding-|time/time-(alarm|timer)\.)"


class Repository:
    """The list of files of a GitHub repository at its newest commit, and the files asked for."""

    def __init__(self, root: Path, name: str) -> None:
        self.name, self.clone, self.files = name, root / "lists" / name, root / "files" / name
        if not self.clone.exists():
            subprocess.run(
                ["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout",
                 f"https://github.com/{name}", str(self.clone)], check=True,
            )  # fmt: skip
        self.commit = self._git("rev-parse", "HEAD").strip()
        self.paths = [path for path in self._git("ls-tree", "-r", "-z", "--name-only", "HEAD").split("\0") if path]

    def _git(self, *words: str) -> str:
        return subprocess.run(["git", "-C", str(self.clone), *words], check=True, capture_output=True, text=True).stdout

    def url(self, path: str) -> str:
        return f"https://raw.githubusercontent.com/{self.name}/{self.commit}/{quote(path)}"

    def get(self, path: str) -> Path:
        target = self.files / self.commit / path
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            urllib.request.urlretrieve(self.url(path), part)
            part.rename(target)
        return target


def probe(path: Path) -> tuple[float, dict]:
    """How long a file is, and what is written in it."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout  # fmt: skip
    data = json.loads(out)["format"]
    return round(float(data["duration"]), 2), {key.lower(): value for key, value in data.get("tags", {}).items()}


def best_start(path: Path, seconds: float) -> float:
    """Where the loudest half minute that opens on a clear attack begins. Short sounds are used whole."""
    if seconds <= CLIP + 5:
        return 0.0
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    samples = array.array("h", raw[: len(raw) // 2 * 2])
    step = RATE // 20  # 50 ms
    frames = [
        (sum(value * value for value in samples[at : at + step : 2]) * 2 / step) ** 0.5
        for at in range(0, len(samples) - step, step)
    ]
    total = [0.0]
    for level in frames:
        total.append(total[-1] + level)

    def mean(first: int, last: int) -> float:
        first, last = max(0, first), min(last, len(frames))
        return (total[last] - total[first]) / (last - first) if last > first else 0.0

    window, usual = int(CLIP * 20), mean(0, len(frames)) or 1.0
    best, start = -1.0, 0
    for at in range(0, len(frames) - window, 2):
        attack = min(2.0, max(0.0, mean(at, at + 6) - mean(at - 6, at)) / usual)
        score = mean(at, at + window) / usual + 0.5 * min(1.5, mean(at, at + 60) / usual) + 0.6 * attack
        score -= 0.25 * at / len(frames)  # the first of two equal choruses
        if score > best:
            best, start = score, at
    return round(max(0.0, start / 20 - 0.05), 2)


def entry(repo: Repository, path: str, source: str, kind: str, title: str, author: str, licence: str, style: str) -> dict:
    file = repo.get(path)
    data = file.read_bytes()
    seconds, _ = probe(file)
    return {
        "title": title, "kind": kind, "source": source, "author": author, "licence": licence,
        "seconds": seconds, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "url": repo.url(path),
        "peaks": peaks(file), "style": style, "start": best_start(file, seconds),
    }  # fmt: skip


def freepd(root: Path) -> Iterator[tuple]:
    repo = Repository(root, FREEPD)
    by_title = {title: style for style, titles in FREEPD_TITLES.items() for title in titles.split(";")}
    wanted = []
    for path in repo.paths:
        folder, _, name = path.partition("/")
        title = name.removesuffix(".mp3")
        style = by_title.get(title) or FREEPD_STYLES.get(folder)
        if name.endswith(".mp3") and style and title not in FREEPD_SKIPPED:
            wanted.append((path, title, style))
    with ThreadPoolExecutor(8) as pool:
        files = list(pool.map(repo.get, [path for path, *_ in wanted]))
    for (path, title, style), file in zip(wanted, files, strict=True):
        seconds, tags = probe(file)
        author = re.sub(r",? *CinematicWaves\.com", "", tags.get("artist", "")).strip()
        if not author or author.startswith("Anonymous") or seconds < 15 or file.stat().st_size > LARGEST_DOWNLOAD:
            continue
        # FreePD gives all as CC0, but some files say otherwise inside: then what the file says is shown.
        licence = "CC-BY-4.0" if "CC BY" in tags.get("album", "") else "CC0-1.0"
        yield repo, path, "FreePD", "ringtone", title.replace("'", "’"), author, licence, style


def tidy(name: str) -> str:
    """A title out of a file name such as "03 HoliznaCC0 - Blue Skies.mp3.ogg"."""
    stem = re.sub(r"(\.(mp3|ogg|wav|flac))+$", "", name)
    stem = re.sub(r"^(\d+ )?(HoliznaCC0|3xBlast) - ", "", stem)
    if stem in OPENGAMEART_TITLES:
        return OPENGAMEART_TITLES[stem]
    stem = re.sub(r"^(rpgchip\d+_|CHIPTUNE_)|( ?\((Jingle|Looped)\))|_\d$", "", stem)
    stem = stem.replace("_", " ").replace("'", "’").strip()
    return stem[0].upper() + stem[1:] if not stem.islower() else stem.title()


def opengameart(root: Path) -> Iterator[tuple]:
    repos = {number: Repository(root, f"zuujis-cc0/opengameart-music-{number}") for number, *_ in OPENGAMEART}
    readmes = {number: repo.get("README.md").read_text(encoding="utf-8") for number, repo in repos.items()}
    for number, slug, style, pattern in OPENGAMEART:
        repo = repos[number]
        author = re.search(rf'<a href="{re.escape(slug)}">.*?</a></b><br><sub>by (.*?) · ', readmes[number])[1]
        for path in repo.paths:
            if path.startswith(slug + "/") and re.search(pattern, path):
                kind = "notification" if style == "notification" else "ringtone"
                if repo.get(path).stat().st_size <= LARGEST_DOWNLOAD:
                    title = tidy(unquote(path.rsplit("/", 1)[1]))
                    yield repo, path, "OpenGameArt", kind, title, author, "CC0-1.0", "" if kind != "ringtone" else style


def sfx(root: Path) -> Iterator[tuple]:
    repo = Repository(root, SFX)
    for path in repo.paths:
        if re.match(SFX_FILES, path):
            name = Path(path).stem.split("-", 1)[1].replace("-", " ").title()
            kind = "alarm" if "/time/" in path else "notification"
            yield repo, path, "SFX Kit", kind, name, "Wyzowl", "CC0-1.0", ""


def main() -> None:
    root = Path(sys.argv[1])
    chosen = [*opengameart(root), *freepd(root), *sfx(root)]
    with ThreadPoolExecutor(4) as pool:
        entries = list(pool.map(lambda words: entry(*words), chosen))
    seen: set[str] = set()
    unique = [item for item in entries if not (item["sha256"] in seen or seen.add(item["sha256"]))]
    titles: Counter[tuple] = Counter()
    for item in unique:  # some authors use a title twice
        key = item["title"], item["author"]
        titles[key] += 1
        if titles[key] > 1:
            item["title"] += f" {titles[key]}"
    lines = ",\n".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in unique)
    OUTPUT.write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    print(f"{len(unique)} sounds, {sum(item['bytes'] for item in unique) / 1e6:.0f} MB to download in all")


if __name__ == "__main__":
    main()
