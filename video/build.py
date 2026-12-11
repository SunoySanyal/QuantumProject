"""Render all scenes, join them, and write subtitles.

    .venv\\Scripts\\python build.py            # final 1080p30
    .venv\\Scripts\\python build.py --preview  # fast 480p15 check
    .venv\\Scripts\\python build.py --preview S3QAOA   # one scene
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from scenes import SCENES  # noqa: E402

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
preview = "--preview" in sys.argv
only = [a for a in sys.argv[1:] if not a.startswith("--")]
qual = (["-ql"], "480p15") if preview else (["-r", "1920,1080", "--fps", "30"], "1080p30")
env = dict(os.environ, PATH=str(HERE / ".venv" / "Scripts") + os.pathsep + os.environ["PATH"])

for sc in only or SCENES:
    print("rendering", sc, flush=True)
    subprocess.run([str(HERE / ".venv" / "Scripts" / "manim"), *qual[0], "--disable_caching",
                    "--progress_bar", "none", "-v", "WARNING", "scenes.py", sc], cwd=HERE, env=env, check=True)

if only:
    sys.exit()

vids = [HERE / "media" / "videos" / "scenes" / qual[1] / f"{sc}.mp4" for sc in SCENES]
lst = HERE / "build" / "concat.txt"
lst.write_text("".join(f"file '{v.as_posix()}'\n" for v in vids))
name = "QAOA_LP_shrinking_explainer" + ("_preview" if preview else "")
out = HERE / f"{name}.mp4"
subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(out)], check=True)


def dur(p):
    e = subprocess.run([FFMPEG, "-i", str(p)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", e).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


timing = json.loads((HERE / "audio" / "timing.json").read_text())


def ts(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


cues, t0 = [], 0.0
for sc, v in zip(SCENES, vids):
    log = json.loads((HERE / "build" / f"{sc}.json").read_text())
    for seg in log["segments"]:
        for c in timing[seg["key"]]["cues"]:
            cues.append((t0 + seg["t"] + c["start"], t0 + seg["t"] + c["end"], c["text"]))
    t0 += dur(v)
(HERE / f"{name}.srt").write_text(
    "\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(cues, 1)), encoding="utf-8")
print(f"wrote {out} ({dur(out) / 60:.1f} min) and {name}.srt")
