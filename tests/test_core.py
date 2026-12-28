from ai_or_real.core import analyze_tags


def test_generator_signature_names_model():
    verdict = analyze_tags({"encoder": "Runway Gen-4 export", "comment": "made with runway"})
    assert verdict.verdict == "ai"
    assert verdict.model_guess is not None and "Runway" in verdict.model_guess


def test_c2pa_is_ai_evidence():
    verdict = analyze_tags({"comment": "c2pa manifest, trainedAlgorithmicMedia"})
    assert verdict.verdict == "ai"


def test_camera_metadata_likely_real():
    verdict = analyze_tags({
        "com.apple.quicktime.make": "Apple",
        "com.apple.quicktime.model": "iPhone 15 Pro",
    })
    assert verdict.verdict == "likely_real"
    assert verdict.model_guess is None


def test_no_evidence_is_unknown_not_fake_certainty():
    verdict = analyze_tags({}, has_audio=True)
    assert verdict.verdict == "unknown"
    assert verdict.confidence < 0.5


def test_weak_signals_alone_do_not_convict():
    verdict = analyze_tags({}, has_audio=False, width=720, height=1280)
    assert verdict.verdict == "unknown"
    assert verdict.evidence  # weak signals are reported, not hidden
