import functools
import hashlib
import http.server
import os
import threading
from pathlib import Path

import pytest

from mobidiag import net
from mobidiag.system import WINDOWS

linux_only = pytest.mark.skipif(WINDOWS, reason="needs Linux")

DATA = bytes(range(256)) * 4000


class Handler(http.server.BaseHTTPRequestHandler):
    """Serves DATA, honouring ranges."""

    ranges: list[str] = []
    #: How much each answer sends before the connection drops; None sends everything.
    limit: int | None = None

    def do_GET(self):
        wanted = self.headers.get("Range")
        self.ranges.append(wanted)
        first = int(wanted[6:-1]) if wanted else 0
        if first >= len(DATA):
            self.send_response(416)
            self.end_headers()
            return
        self.send_response(206 if wanted else 200)
        self.send_header("Content-Length", str(len(DATA) - first))
        self.end_headers()
        end = len(DATA) if self.limit is None else first + self.limit
        self.wfile.write(DATA[first:end])

    def log_message(self, *args):
        pass


@pytest.fixture
def server(monkeypatch, tmp_path):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(net, "RETRY_SECONDS", 0)
    monkeypatch.setattr(net, "CHUNK", 64 * 1024)
    Handler.ranges, Handler.limit = [], None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}/file"
    httpd.shutdown()


def test_download_reports_progress_and_checks_the_digest(server, tmp_path):
    seen = []
    digest = hashlib.sha256(DATA).hexdigest()
    path = net.download(server, tmp_path / "a", ("sha256", digest), lambda done, total: seen.append((done, total)))
    assert path.read_bytes() == DATA
    assert seen[-1] == (len(DATA), len(DATA))


def test_download_continues_a_partial_file(server, tmp_path):
    (tmp_path / "a.part").write_bytes(DATA[:1000])
    net.download(server, tmp_path / "a", ("sha256", hashlib.sha256(DATA).hexdigest()))
    assert Handler.ranges == ["bytes=1000-"]


def test_a_dropped_download_is_taken_up_again(server, tmp_path):
    Handler.limit = 100_000
    path = net.download(server, tmp_path / "a", ("sha256", hashlib.sha256(DATA).hexdigest()))
    assert path.read_bytes() == DATA
    assert len(Handler.ranges) > net.RETRIES  # as long as something arrives it goes on


def test_a_download_that_gets_nowhere_ends_and_keeps_what_it_has(server, tmp_path):
    def progress(done, _):
        Handler.limit = 0

    Handler.limit = 100_000
    with pytest.raises(net.NetworkError, match="Start it again"):
        net.download(server, tmp_path / "a", None, progress)
    assert len(Handler.ranges) == 1 + net.RETRIES
    kept = (tmp_path / "a.part").read_bytes()
    assert kept and DATA.startswith(kept)


def test_an_address_that_does_not_answer_is_not_tried_twice(server, tmp_path):
    Handler.limit = 0
    with pytest.raises(net.NetworkError):
        net.download(server, tmp_path / "a")
    assert len(Handler.ranges) == 1


def test_download_finishes_a_complete_partial_file(server, tmp_path):
    (tmp_path / "a.part").write_bytes(DATA)
    assert net.download(server, tmp_path / "a").read_bytes() == DATA


def test_wrong_digest_deletes_the_file(server, tmp_path):
    with pytest.raises(net.NetworkError, match="checksum"):
        net.download(server, tmp_path / "a", ("sha256", "0" * 64))
    assert list(tmp_path.glob("a*")) == []


def test_stop_keeps_the_partial_file(server, tmp_path):
    stop = threading.Event()
    with pytest.raises(net.Cancelled):
        net.download(server, tmp_path / "a", None, lambda done, total: stop.set(), stop)
    assert 0 < (tmp_path / "a.part").stat().st_size < len(DATA)


def test_two_downloads_of_one_file_do_not_disturb_each_other(server, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    digest = hashlib.sha256(DATA).hexdigest()
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(net.download, server, tmp_path / "file", ("sha256", digest)) for _ in range(6)]
        assert {job.result() for job in jobs} == {tmp_path / "file"}
    assert (tmp_path / "file").read_bytes() == DATA
    assert not (tmp_path / "file.part").exists()


@linux_only
def test_a_partial_file_that_vanishes_while_it_is_claimed_is_opened_anew(server, tmp_path, monkeypatch):
    look, gone = Path.stat, []

    def stat(self, **options):
        if self.name == "file.part" and len(gone) < 3:
            gone.append(self)
            self.unlink(missing_ok=True)
            raise FileNotFoundError(self)
        return look(self, **options)

    # exists() still finds it, and the next look does not.
    monkeypatch.setattr(Path, "exists", lambda self, **options: os.path.lexists(self))
    monkeypatch.setattr(Path, "stat", stat)
    assert net.download(server, tmp_path / "file").read_bytes() == DATA
    assert len(gone) == 3


def test_json_falls_back_to_the_second_address_then_to_an_old_copy(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    working = {"https://b.example/x"}

    class Response:
        def json(self):
            return {"ok": 1}

    def get(url, **kwargs):
        if url not in working:
            raise net.NetworkError("down")
        return Response()

    monkeypatch.setattr(net, "_get", get)
    fetch = functools.partial(net.get_json, ["https://a.example/x", "https://b.example/x"])
    assert fetch(max_age=0) == {"ok": 1}
    working.clear()
    assert fetch(max_age=0) == {"ok": 1}
    with pytest.raises(net.NetworkError):
        net.get_json("https://a.example/other")
