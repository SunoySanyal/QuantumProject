# Explainer video

A ~7.5-minute narrated explainer of the paper (MaxCut/QUBO, depth-1 QAOA, the closed-form angle
estimate, the cycle relaxation, LP shrinking, hardware results). It's animated with
[Manim Community](https://www.manim.community/) in a 3Blue1Brown-like style.

Output: `QAOA_LP_shrinking_explainer.mp4` (1080p30) + `QAOA_LP_shrinking_explainer.srt` (subtitles).

| File | Purpose |
|---|---|
| `make_data.py` | Computes every number the scenes show (statevector QAOA, landscape, LP, shrinking) with `qshrink`. Run with the **project** venv. |
| `narration.py` | Voice-over script, one entry per segment. |
| `tts.py` | Turns the script into audio (`edge-tts`, Microsoft neural voice; the text is sent to that online service). |
| `scenes.py` | The eight Manim scenes; `say(key)` syncs animation to each audio segment. |
| `build.py` | Renders all scenes, concatenates them and writes the `.srt`. |

## Rebuild

```powershell
py -3.12 -m venv video\.venv
video\.venv\Scripts\pip install manim edge-tts imageio-ffmpeg
Copy-Item video\.venv\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-*.exe video\.venv\Scripts\ffmpeg.exe
.venv\Scripts\python video\make_data.py          # project venv
video\.venv\Scripts\python video\tts.py          # all segments, or e.g. `tts.py m3`
cd video; .venv\Scripts\python build.py           # add --preview for a fast 480p check
```

LaTeX (MiKTeX) is needed for the formulas.
