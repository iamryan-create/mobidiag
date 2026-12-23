"""Cut and convert sounds with PyAV, which carries its own FFmpeg libraries."""

from __future__ import annotations

import array
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

from .system import WINDOWS, python, quiet

RATE = 44100
#: iOS plays ringtones of up to 40 seconds.
IPHONE_LIMIT = 39.0
FADE_SECONDS = 1.5


class AudioError(RuntimeError):
    """The file is not a sound this computer can read; the message is for the user."""


def _stereo_blocks(path: Path) -> Iterator[array.array]:
    """The sound as blocks of interleaved 16-bit stereo samples at RATE."""
    import av

    try:
        with av.open(str(path)) as container:
            if not container.streams.audio:
                raise AudioError(f"{path.name} holds no sound.")
            resampler = av.AudioResampler(format="s16", layout="stereo", rate=RATE)
            for frame in container.decode(container.streams.audio[0]):
                for out in resampler.resample(frame):
                    yield array.array("h", bytes(out.planes[0])[: out.samples * 4])
            for out in resampler.resample(None):
                yield array.array("h", bytes(out.planes[0])[: out.samples * 4])
    except av.FFmpegError as exc:
        raise AudioError(f"{path.name} is not a sound file this program can read.") from exc


def load(path: Path, limit: float = 1200) -> array.array:
    """The whole sound, up to ``limit`` seconds, as interleaved stereo samples."""
    samples = array.array("h")
    for block in _stereo_blocks(path):
        samples.extend(block)
        if len(samples) >= limit * RATE * 2:
            break
    if not samples:
        raise AudioError(f"{path.name} is empty.")
    return samples


def seconds(samples: array.array) -> float:
    return len(samples) / 2 / RATE


def peaks(samples: array.array, count: int) -> list[float]:
    """Loudness of ``count`` equal slices, between 0 and 1."""
    step = len(samples) / count
    levels = []
    for index in range(count):
        first, last = int(index * step), max(int((index + 1) * step), int(index * step) + 1)
        # Enough points to draw a bar; reading every sample of a long song takes seconds.
        chunk = samples[first : last : max(1, (last - first) // 400)]
        levels.append((sum(value * value for value in chunk) / max(1, len(chunk))) ** 0.5)
    top = max(levels) or 1.0
    return [round(level / top, 3) for level in levels]


def cut(samples: array.array, start: float, length: float, fade: bool = True) -> array.array:
    """A part of the sound, faded at the ends that were cut so that it does not click."""
    first = min(int(start * RATE), len(samples) // 2) * 2
    last = min(first + int(length * RATE) * 2, len(samples))
    part = samples[first:last]
    if not part:
        raise AudioError("The chosen part is past the end of the sound.")
    if fade:
        frames = min(int(FADE_SECONDS * RATE), len(part) // 4)
        fade_in, fade_out = first > 0, last < len(samples)
        total = len(part) // 2
        for index in range(frames):
            gain = index / frames
            if fade_in:
                part[index * 2] = int(part[index * 2] * gain)
                part[index * 2 + 1] = int(part[index * 2 + 1] * gain)
            if fade_out:
                tail = (total - 1 - index) * 2
                part[tail] = int(part[tail] * gain)
                part[tail + 1] = int(part[tail + 1] * gain)
    return part


def save(samples: array.array, target: Path) -> Path:
    """Write ``.m4r`` / ``.m4a`` (AAC) or ``.wav``, by the extension of ``target``."""
    import av

    wav = target.suffix == ".wav"
    target.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(target), "w", format="wav" if wav else "ipod") as container:
        stream = container.add_stream("pcm_s16le" if wav else "aac", rate=RATE, layout="stereo")
        if not wav:
            stream.codec_context.bit_rate = 192_000
        resampler = av.AudioResampler(format=stream.codec_context.format, layout="stereo", rate=RATE)
        fifo = av.AudioFifo()
        block = 1024
        position = 0
        for first in range(0, len(samples), block * 2 * 64):
            chunk = samples[first : first + block * 2 * 64]
            frame = av.AudioFrame(format="s16", layout="stereo", samples=len(chunk) // 2)
            frame.planes[0].update(chunk.tobytes().ljust(frame.planes[0].buffer_size, b"\0"))
            frame.sample_rate = RATE
            frame.pts = position
            position += frame.samples
            for converted in resampler.resample(frame):
                fifo.write(converted)
            while (piece := fifo.read(block)) is not None:
                container.mux(stream.encode(piece))
        for piece in (fifo.read(block, partial=True),):
            if piece is not None:
                container.mux(stream.encode(piece))
        container.mux(stream.encode(None))
    return target


#: Command-line players, in the order they are tried. Each plays a WAV file and exits.
_PLAYERS = (
    ("pw-play",),
    ("paplay",),
    ("aplay", "-q"),
    ("ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"),
    ("mpv", "--no-video", "--really-quiet"),
)


#: Windows plays it by itself. In a process of its own it can be stopped like the others.
_WINDOWS_PLAYER = "import sys, winsound; winsound.PlaySound(sys.argv[1], winsound.SND_FILENAME)"


def play(path: Path) -> subprocess.Popen:
    """Start playing a WAV file. Stop it by terminating the returned process."""
    if WINDOWS:
        return subprocess.Popen([python(), "-I", "-c", _WINDOWS_PLAYER, str(path)], **quiet())
    for command in _PLAYERS:
        if shutil.which(command[0]):
            return subprocess.Popen(
                [*command, str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
    raise AudioError("No sound player found. Install PipeWire's pw-play, alsa-utils or FFmpeg.")
