"""Downloads: cached JSON and large files with resume and checksum."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, BinaryIO

from . import REPOSITORY_URL, __version__
from .paths import cache_dir
from .system import WINDOWS, try_lock

#: Wikimedia also asks for a way to reach the project: only it is given one.
USER_AGENT = f"mobidiag/{__version__}"
TIMEOUT = 20
CHUNK = 256 * 1024
#: How often a dropped download is taken up again without getting any further.
RETRIES = 5
RETRY_SECONDS = 2

#: progress(bytes done, bytes in all or 0 when unknown)
Progress = Callable[[int, int], None]


class NetworkError(RuntimeError):
    """A download failed; the message is meant for the user."""


class ConnectionLost(NetworkError):
    """The server could not be reached or went silent: trying again may help."""


class Cancelled(Exception):
    """The user stopped the operation."""


def _get(url: str, **kwargs: Any) -> Any:
    import requests

    host = url.split("/")[2]
    agent = f"{USER_AGENT} ({REPOSITORY_URL})" if host.endswith(".wikimedia.org") else USER_AGENT
    headers = {"User-Agent": agent, **kwargs.pop("headers", {})}
    try:
        response = requests.get(url, headers=headers, timeout=TIMEOUT, **kwargs)
    except requests.RequestException as exc:
        raise ConnectionLost(f"Could not reach {host}. Check the connection.") from exc
    if response.status_code not in (200, 206, 416):
        raise NetworkError(f"{host} answered {response.status_code}.")
    return response


def fetch_json(url: str) -> Any:
    """Fetch JSON as it is now."""
    try:
        return _get(url).json()
    except ValueError as exc:
        raise NetworkError(f"{url.split('/')[2]} sent something unexpected.") from exc


def get_json(urls: str | list[str], max_age: float = 3600) -> Any:
    """Fetch JSON from the first address that answers, keeping it on disk for ``max_age`` seconds.

    When no address answers, an older copy is better than nothing and is returned.
    """
    urls = [urls] if isinstance(urls, str) else urls
    path = cache_dir() / "json" / (hashlib.sha256(urls[0].encode()).hexdigest() + ".json")
    try:
        cached = json.loads(path.read_text(encoding="utf-8"))
        age = time.time() - path.stat().st_mtime
    except (OSError, ValueError):
        cached, age = None, float("inf")
    if cached is not None and 0 <= age < max_age:
        return cached

    problem: NetworkError | None = None
    for url in urls:
        try:
            data = fetch_json(url)
        except NetworkError as exc:
            problem = problem or exc
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(f".{os.getpid()}-{threading.get_ident()}.tmp")
        temporary.write_text(json.dumps(data), encoding="utf-8")
        temporary.replace(path)
        return data
    if cached is not None:
        return cached
    raise problem or NetworkError("No address to download from.")


def file_digest(path: Path, algorithm: str, stop: threading.Event | None = None) -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            if stop is not None and stop.is_set():
                raise Cancelled
            digest.update(chunk)
    return digest.hexdigest()


def download(
    url: str,
    target: Path,
    checksum: tuple[str, str] | None = None,
    progress: Progress | None = None,
    stop: threading.Event | None = None,
) -> Path:
    """Download ``url`` to ``target``, continuing a partial download.

    :param checksum: algorithm and expected hex digest. A file that does not match is deleted.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    with _claim(target.with_name(target.name + ".part"), stop) as (part, waited):
        if waited and target.exists():
            _drop(part)  # someone else has just finished it
            return target
        _fetch_all(url, part, progress, stop)
        if checksum is not None:
            algorithm, expected = checksum
            if file_digest(Path(part.name), algorithm, stop) != expected.lower():
                _drop(part)
                raise NetworkError(f"{target.name} does not match its published checksum and was deleted.")
        if WINDOWS:
            part.close()  # it does not rename or delete a file that is open
        Path(part.name).replace(target)
    return target


def _drop(part: BinaryIO) -> None:
    if WINDOWS:
        part.close()
    Path(part.name).unlink()


@contextmanager
def _claim(path: Path, stop: threading.Event | None) -> Iterator[tuple[BinaryIO, bool]]:
    """Open a partial file for one download at a time, also among several windows."""
    if WINDOWS:
        with _claim_beside(path, stop) as claimed:
            yield claimed
        return
    waited = False
    while True:
        with path.open("ab") as file:
            waited = _wait_for(file, stop) or waited
            # The one we waited for has renamed or deleted the file we opened: open it anew.
            # It can also vanish while we look, so ask only once.
            try:
                ours = os.path.samestat(path.stat(), os.fstat(file.fileno()))
            except FileNotFoundError:
                ours = False
            if ours:
                yield file, waited
                return


def _wait_for(file: BinaryIO, stop: threading.Event | None) -> bool:
    """Lock a file. True when somebody else had it before."""
    waited = False
    while not try_lock(file):
        waited = True
        if stop is not None and stop.is_set():
            raise Cancelled
        time.sleep(0.1)
    return waited


@contextmanager
def _claim_beside(path: Path, stop: threading.Event | None) -> Iterator[tuple[BinaryIO, bool]]:
    """The same with a second file for the lock, for a system that cannot rename the one that is open."""
    guard = path.with_name(path.name + ".lock")
    try:
        with guard.open("ab") as lock:
            waited = _wait_for(lock, stop)
            with path.open("ab") as file:
                yield file, waited
    finally:
        try:
            guard.unlink()
        except OSError:
            pass  # someone else waits for it


def _fetch_all(url: str, part: BinaryIO, progress: Progress | None, stop: threading.Event | None) -> None:
    """Download everything, going on from where it was when the connection drops.

    A firmware file takes long enough for that to happen. It gives up when RETRIES attempts in a row
    bring nothing new, or at once when the very first one does.
    """
    start = reached = part.seek(0, os.SEEK_END)
    failures = 0
    while True:
        try:
            return _fetch(url, part, progress, stop)
        except ConnectionLost:
            size = part.seek(0, os.SEEK_END)
            failures = 1 if size > reached else failures + 1
            reached = max(reached, size)
            if reached == start or failures > RETRIES:
                raise
        pause = RETRY_SECONDS * failures
        if stop is None:
            time.sleep(pause)
        elif stop.wait(pause):
            raise Cancelled


def _fetch(url: str, part: BinaryIO, progress: Progress | None, stop: threading.Event | None) -> None:
    import requests

    done = part.seek(0, os.SEEK_END)
    response = _get(url, stream=True, headers={"Range": f"bytes={done}-"} if done else {})
    with response:
        if response.status_code == 416:
            return  # nothing left to fetch
        if response.status_code == 200:
            done = 0  # the server ignored the range and starts over
            part.truncate(0)
        total = done + int(response.headers.get("content-length") or 0)
        try:
            for chunk in response.iter_content(CHUNK):
                if stop is not None and stop.is_set():
                    raise Cancelled
                part.write(chunk)
                done += len(chunk)
                if progress is not None:
                    progress(done, total)
        except requests.RequestException as exc:
            raise ConnectionLost("The download was interrupted. Start it again to continue.") from exc
        finally:
            part.flush()
