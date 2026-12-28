# ai-or-real

Give it a video (or a direct link to one). It tells you whether the file
carries **evidence** of AI generation, evidence of a real camera, or not
enough evidence either way — and names the model/tool **only when the file
itself carries that signature**.

```bash
ai-or-real suspicious.mp4
```

```
Verdict: AI-GENERATED (evidence found)
Confidence: 80%
Model/tool signature: Runway Gen-4
Evidence:
  [ai] metadata signature of Runway Gen-4
  [weak] no audio stream (common in raw AI generations)
```

## The honest part

No tool can prove a video is real, and naming an exact AI model from pixels
alone is guesswork dressed as certainty. Social platforms also strip most
metadata on upload, which destroys the best evidence.

So this tool checks what is actually checkable:

1. **Provenance** — C2PA / Content Credentials manifests and IPTC
   `DigitalSourceType` declarations that generators embed.
2. **Generator signatures** — encoder/software strings left by Sora, Veo,
   Runway, Pika, Kling, Luma, Hailuo, Midjourney, Stable Diffusion,
   Firefly, FLUX and others. This is the only reliable way to name a model.
3. **Camera evidence** — make/model/GPS/capture metadata real recordings
   usually carry.
4. **Weak signals** — missing audio, generator-style resolutions with no
   camera metadata. Reported, never decisive alone.

Verdicts: `ai`, `likely_real`, or `unknown` — with a confidence that never
pretends to be 100%.

## Install

Python 3.10+ and [ffmpeg](https://ffmpeg.org/) (`ffprobe` on PATH).

```bash
pip install ai-or-real
# or from source
git clone https://github.com/deutsch1dali-jpg/ai-or-real
cd ai-or-real && pip install .
```

## Usage

```bash
ai-or-real video.mp4
ai-or-real https://example.com/clip.mp4   # direct file links
ai-or-real --json video.mp4
```

TikTok/YouTube/Instagram page links are not direct files: download the
video first, then check the file. Note that platform downloads usually have
metadata stripped, so `unknown` is a common and honest answer there.

## Python API

```python
from ai_or_real.core import analyze_file

verdict = analyze_file("clip.mp4")
print(verdict.verdict, verdict.confidence, verdict.model_guess)
```

## Roadmap

- Frame-level artifact heuristics (hands/text/temporal flicker scoring)
- Audio spectrogram checks for synthetic voices
- Batch mode with a summary table

## License

MIT
