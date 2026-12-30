"""Hand a picture to a phone on the same Wi-Fi: a small page that only this computer serves, and its QR code.

An iPhone lets nobody but its owner change the wallpaper, and takes no picture into its library over USB.
"""

from __future__ import annotations

import html
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = """<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
body{{margin:0;padding:24px 20px 40px;background:#000;color:#f5f5f5;font:17px/1.45 -apple-system,system-ui,sans-serif}}
h1{{margin:0 0 14px;font-size:26px;letter-spacing:-.02em}} ol{{margin:0 0 22px;padding-left:22px}} li{{margin:6px 0}}
img{{display:block;width:min(100%,340px);margin:auto;border-radius:24px}}</style>
<h1>{title}</h1>
<ol><li>Touch and hold the picture, then <b>Save to Photos</b>.</li>
<li>Open it in <b>Photos</b>, tap <b>Share</b>, then <b>Use as Wallpaper</b>.</li></ol>
<img src="picture{suffix}" alt="{title}">
"""
_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


class ShareError(RuntimeError):
    """The picture cannot be handed over; the message is for the user."""


def address() -> str:
    """The address of this computer on its network."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # sends nothing: it only asks which way packets would leave
            found = probe.getsockname()[0]
        except OSError:
            found = ""
    if not found or found.startswith("127."):
        raise ShareError("This computer is not on a network. Connect it to the same Wi-Fi as the phone.")
    return found


class Share:
    """One picture under an address that cannot be guessed, until ``stop``."""

    def __init__(self, picture: Path, title: str, host: str | None = None) -> None:
        data, suffix = picture.read_bytes(), picture.suffix.lower()
        page = PAGE.format(title=html.escape(title), suffix=suffix).encode()
        token = secrets.token_urlsafe(6)
        found = {f"/{token}": ("text/html; charset=utf-8", page), f"/{token}/": ("text/html; charset=utf-8", page)}
        found[f"/{token}/picture{suffix}"] = (_TYPES.get(suffix, "application/octet-stream"), data)

        class Handler(BaseHTTPRequestHandler):
            timeout = 20

            def do_GET(self) -> None:  # noqa: N802
                kind, body = found.get(self.path.partition("?")[0], ("", b""))
                if not kind:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_: object) -> None:
                pass

        host = host or address()
        try:
            self._server = ThreadingHTTPServer((host, 0), Handler)
        except OSError as exc:
            raise ShareError(f"The page for the phone could not be opened: {exc}") from exc
        self._server.daemon_threads = True
        self.url = f"http://{host}:{self._server.server_address[1]}/{token}/"
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def qr_code(text: str, target: Path) -> Path:
    import segno

    target.parent.mkdir(parents=True, exist_ok=True)
    segno.make(text, error="m", micro=False).save(str(target), scale=8, border=3)
    return target
