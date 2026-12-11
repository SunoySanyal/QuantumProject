"""Generate the voice-over: one MP3 + subtitle cues per narration segment.

    video\\.venv\\Scripts\\python video\\tts.py

Uses Microsoft Edge's online neural voices via the ``edge-tts`` package (the narration text is
sent to that service). Writes video/audio/<key>.mp3 and video/audio/timing.json.
"""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

import edge_tts
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from narration import SEGMENTS  # noqa: E402

VOICE = "en-US-AndrewNeural"
RATE = "-4%"
AUDIO = HERE / "audio"
AUDIO.mkdir(exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def duration(path: Path) -> float:
    out = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


async def one(key: str, text: str) -> dict:
    mp3 = AUDIO / f"{key}.mp3"
    cues = []
    comm = edge_tts.Communicate(text, VOICE, rate=RATE, boundary="SentenceBoundary")
    with open(mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] in ("SentenceBoundary", "WordBoundary"):
                cues.append({"start": chunk["offset"] / 1e7,
                             "end": (chunk["offset"] + chunk["duration"]) / 1e7,
                             "text": chunk["text"]})
    # wav copy: Manim's audio mixing (pydub) reads wav without extra codecs
    wav = AUDIO / f"{key}.wav"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "48000", "-ac", "2",
                    str(wav)], check=True)
    return {"duration": duration(wav), "cues": cues}


async def main(keys):
    timing_path = AUDIO / "timing.json"
    timing = json.loads(timing_path.read_text()) if timing_path.exists() else {}
    for key in keys:
        timing[key] = await one(key, SEGMENTS[key])
        print(f"{key}: {timing[key]['duration']:.1f}s")
    timing_path.write_text(json.dumps(timing, indent=1))
    total = sum(timing[k]["duration"] for k in SEGMENTS if k in timing)
    print(f"total narration {total / 60:.1f} min")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or list(SEGMENTS)))
