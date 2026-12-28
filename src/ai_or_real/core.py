"""Evidence-based AI-vs-real analysis.

Honest scope: no tool can prove a video is real, and naming the exact AI
model from pixels alone is guesswork. What CAN be checked is evidence:

1. Provenance metadata (C2PA / Content Credentials, IPTC DigitalSourceType)
   that generators and editors embed.
2. Generator signatures left in file metadata (encoder tags, software
   strings) — this is the only reliable way to name a model/tool.
3. Camera evidence (make/model, GPS, capture timestamps) that real
   recordings usually carry and generations usually lack.
4. Weak structural signals (missing audio, unusual fps/resolution combos).

The verdict is therefore one of: "ai" (positive AI evidence found),
"likely_real" (camera evidence, no AI evidence), or "unknown" — never a
fake 100% claim.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

# Metadata substrings -> the generator/tool that typically leaves them.
GENERATOR_SIGNATURES: dict[str, str] = {
    "sora": "OpenAI Sora",
    "openai": "OpenAI",
    "veo": "Google Veo",
    "imagen": "Google Imagen",
    "runway": "Runway",
    "gen-3": "Runway Gen-3",
    "gen-4": "Runway Gen-4",
    "pika": "Pika",
    "kling": "Kling AI",
    "luma": "Luma Dream Machine",
    "hailuo": "MiniMax Hailuo",
    "minimax": "MiniMax",
    "midjourney": "Midjourney",
    "stable diffusion": "Stable Diffusion",
    "stability": "Stability AI",
    "firefly": "Adobe Firefly",
    "dall-e": "OpenAI DALL-E",
    "dalle": "OpenAI DALL-E",
    "flux": "FLUX",
    "wan2": "Wan",
    "hunyuan": "HunyuanVideo",
    "cogvideo": "CogVideo",
    "capcut": "CapCut (editor, may contain AI effects)",
    "cantina": "Cantina",
}

AI_SOURCE_TYPES = (
    "trainedalgorithmicmedia",
    "algorithmicallyenhanced",
    "compositewithtrainedalgorithmicmedia",
)

CAMERA_KEYS = ("make", "model", "com.apple.quicktime.make",
               "com.apple.quicktime.model", "gps", "location")


@dataclass
class Evidence:
    kind: str       # "ai" | "camera" | "weak"
    detail: str


@dataclass
class Verdict:
    verdict: str    # "ai" | "likely_real" | "unknown"
    confidence: float
    model_guess: str | None
    evidence: list[Evidence] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "confidence": round(self.confidence, 2),
            "model_guess": self.model_guess,
            "evidence": [{"kind": e.kind, "detail": e.detail} for e in self.evidence],
        }


def _flatten_tags(data: dict) -> dict[str, str]:
    tags: dict[str, str] = {}
    fmt = data.get("format", {})
    for key, value in (fmt.get("tags") or {}).items():
        tags[key.lower()] = str(value)
    for stream in data.get("streams", []):
        for key, value in (stream.get("tags") or {}).items():
            tags.setdefault(key.lower(), str(value))
    return tags


def probe_metadata(path: str | Path) -> dict:
    if shutil.which("ffprobe") is None:
        raise RuntimeError("ffprobe not found. Install ffmpeg first.")
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def analyze_tags(tags: dict[str, str], *, has_audio: bool = True,
                 width: int = 0, height: int = 0, is_video: bool = True) -> Verdict:
    """Pure rule engine over metadata tags (unit-testable without files)."""
    evidence: list[Evidence] = []
    model_guess: str | None = None
    blob = " ".join(f"{k}={v}" for k, v in tags.items()).lower()

    # 1. Provenance: C2PA / Content Credentials / IPTC source type.
    if "c2pa" in blob or "content credentials" in blob or "contentauthenticity" in blob:
        evidence.append(Evidence("ai", "C2PA / Content Credentials provenance manifest present"))
    for source_type in AI_SOURCE_TYPES:
        if source_type in blob.replace(" ", "").replace("-", ""):
            evidence.append(Evidence("ai", f"IPTC DigitalSourceType declares AI media ({source_type})"))
            break

    # 2. Generator signatures -> the only honest way to name a model.
    for needle, name in GENERATOR_SIGNATURES.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", blob):
            evidence.append(Evidence("ai", f"metadata signature of {name}"))
            if model_guess is None and "editor" not in name:
                model_guess = name

    # 3. Camera evidence.
    camera_hits = [k for k in CAMERA_KEYS if any(k in key for key in tags)]
    if camera_hits:
        evidence.append(Evidence(
            "camera",
            "camera metadata present: " + ", ".join(
                f"{k}={tags[k]}" for k in tags if any(c in k for c in CAMERA_KEYS)
            )[:160],
        ))

    # 4. Weak structural signals (never decisive alone).
    if is_video and not has_audio:
        evidence.append(Evidence("weak", "no audio stream (common in raw AI generations)"))
    if (width, height) in {(1280, 720), (720, 1280), (1024, 1024), (1920, 1080)} and not camera_hits:
        evidence.append(Evidence("weak", f"clean generator-style resolution {width}x{height} with no camera metadata"))

    ai_hits = [e for e in evidence if e.kind == "ai"]
    if ai_hits:
        confidence = min(0.95, 0.65 + 0.15 * len(ai_hits))
        return Verdict("ai", confidence, model_guess, evidence)
    if camera_hits:
        return Verdict("likely_real", 0.75, None, evidence)
    return Verdict("unknown", 0.4, None, evidence)


def analyze_file(path: str | Path) -> Verdict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(str(p))
    data = probe_metadata(p)
    tags = _flatten_tags(data)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    return analyze_tags(
        tags,
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
        width=int(video.get("width") or 0),
        height=int(video.get("height") or 0),
        is_video=float(data.get("format", {}).get("duration") or 0) > 0.5,
    )
