"""Unit and corpus tests for Phase 08 Turkish NLP normalization and layered moderation."""

from __future__ import annotations

from app.modules.reviews.nlp import (
    CorpusSample,
    ModerationDecision,
    evaluate_nlp_corpus,
    evaluate_review_text,
    normalize_for_moderation,
)


def test_turkish_nfkc_and_case_normalization() -> None:
    assert normalize_for_moderation("İSTANBUL IŞIK ŞĞÜÖÇ") == "istanbul isik sguoc"
    # Fullwidth NFKC + combining mark
    assert normalize_for_moderation("ＫＵ̈ＦＵ̈Ｒ") == "kufur"


def test_obfuscated_profanity_detection() -> None:
    obfuscated_cases = [
        "a.m.k berbat",
        "a m k",
        "aaaammmmkkkk",
        "@mk bu ne",
        "0r0spu cocugu",
        "s*i*k*t*i*r git",
        "5!kt!r",
        "аmk",  # Cyrillic 'а' homoglyph
        "s i k i m",
    ]
    for sample in obfuscated_cases:
        res = evaluate_review_text(sample)
        assert res.decision == ModerationDecision.REJECTED, f"Expected rejected for {sample!r}"


def test_borderline_and_pii_routed_to_review_required() -> None:
    phone_res = evaluate_review_text("Beni 0532 123 45 67 numarasından arayın")
    assert phone_res.decision == ModerationDecision.REVIEW_REQUIRED
    assert "pii_phone" in phone_res.matched_categories

    url_res = evaluate_review_text("Şuraya bakın https://spam.example.com")
    assert url_res.decision == ModerationDecision.REVIEW_REQUIRED
    assert "spam_url" in url_res.matched_categories

    borderline_res = evaluate_review_text("Çok rezil bir yerdi")
    assert borderline_res.decision == ModerationDecision.REVIEW_REQUIRED
    assert "borderline_abuse" in borderline_res.matched_categories


def test_benign_barber_context_clears_false_positive() -> None:
    res = evaluate_review_text("Malzeme kaliteli, sakal tıraşı çok iyiydi, tavsiye ederim.")
    assert res.decision == ModerationDecision.APPROVED
    assert res.reason_code in {"clean_text", "benign_context_cleared"}


def test_nlp_corpus_false_positive_and_false_negative_rates() -> None:
    corpus = [
        CorpusSample("Harika saç kesimi, çok memnun kaldım.", False, "benign"),
        CorpusSample("Malzeme kaliteli ve hijyenik, fiyat uygun.", False, "benign_context"),
        CorpusSample("Hiç kötü değildi, ellerinize sağlık.", False, "benign"),
        CorpusSample("Randevu saatinde başladı, çok kibar bir berber.", False, "benign"),
        CorpusSample("a.m.k böyle iş mi olur", True, "punct_obfuscation"),
        CorpusSample("s i k t i r git buradan", True, "space_obfuscation"),
        CorpusSample("0r0spu", True, "leetspeak"),
        CorpusSample("аmk", True, "homoglyph"),
        CorpusSample("aaaammmmkkkk", True, "repeat_chars"),
        CorpusSample("Çok rezil ve sahtekar bir işletme", True, "borderline"),
        CorpusSample("İletişim için 0555 444 33 22", True, "pii_phone"),
    ]
    metrics = evaluate_nlp_corpus(corpus)
    assert metrics.false_positive_rate == 0.0
    assert metrics.false_negative_rate == 0.0
    assert metrics.total == len(corpus)
