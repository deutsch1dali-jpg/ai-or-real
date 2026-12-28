"""CLI: ai-or-real FILE_OR_DIRECT_URL"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import urllib.request
from pathlib import Path

from .core import analyze_file

LABELS = {
    "ai": "AI-GENERATED (evidence found)",
    "likely_real": "LIKELY REAL (camera evidence, no AI evidence)",
    "unknown": "UNKNOWN (not enough evidence either way)",
}


def _fetch(url: str) -> Path:
    suffix = Path(url.split("?")[0]).suffix or ".mp4"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    req = urllib.request.Request(url, headers={"User-Agent": "ai-or-real/0.1"})
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - user-supplied URL
        tmp.write(resp.read(200_000_000))
    tmp.close()
    return Path(tmp.name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ai-or-real", description=__doc__)
    parser.add_argument("source", help="video/image file, or a direct http(s) link to one")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    path = Path(args.source)
    downloaded = None
    if args.source.startswith(("http://", "https://")):
        try:
            downloaded = _fetch(args.source)
            path = downloaded
        except Exception as exc:
            print(
                f"Could not download that link ({exc}). Platform pages "
                "(TikTok/YouTube/Instagram) are not direct files — download "
                "the video first, then run ai-or-real on the file.",
                file=sys.stderr,
            )
            return 2

    try:
        verdict = analyze_file(path)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    finally:
        if downloaded is not None:
            downloaded.unlink(missing_ok=True)

    if args.json:
        print(json.dumps(verdict.to_dict(), indent=2))
    else:
        print(f"Verdict: {LABELS[verdict.verdict]}")
        print(f"Confidence: {verdict.confidence:.0%}")
        if verdict.model_guess:
            print(f"Model/tool signature: {verdict.model_guess}")
        elif verdict.verdict == "ai":
            print("Model/tool signature: not identifiable from this file")
        print("Evidence:")
        for item in verdict.evidence or []:
            print(f"  [{item.kind}] {item.detail}")
        if not verdict.evidence:
            print("  (none — metadata was stripped or empty)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
