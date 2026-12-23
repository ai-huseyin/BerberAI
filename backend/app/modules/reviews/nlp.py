"""Backend-authoritative Turkish NLP normalization and layered review moderation."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class ModerationDecision(StrEnum):
    """Tri-state automated NLP moderation outcome."""

    APPROVED = "approved"
    REVIEW_REQUIRED = "review_required"
    REJECTED = "rejected"


@dataclass(frozen=True)
class ModerationEvaluation:
    """Result of layered NLP moderation without storing raw user text."""

    decision: ModerationDecision
    nlp_score: Decimal
    reason_code: str
    matched_categories: tuple[str, ...]
    normalized_token_count: int


@dataclass(frozen=True)
class CorpusSample:
    """Labeled test sample for measuring false-positive and false-negative rates."""

    text: str
    expected_abusive: bool
    category: str = "general"


@dataclass(frozen=True)
class CorpusMetrics:
    """Precision/recall/FP/FN evaluation summary for the NLP pipeline."""

    total: int
    true_positives: int
    true_negatives: int
    false_positives: int
    false_negatives: int
    false_positive_rate: float
    false_negative_rate: float


_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")
_MULTI_SPACE_RE = re.compile(r"\s+")
_REPEAT_CHAR_RE = re.compile(r"(.)\1{2,}")
_NON_ALNUM_SPACE_RE = re.compile(r"[^a-z0-9\s]")
_PHONE_RE = re.compile(r"(?:\+?90|0)?\s*5\d{2}[\s\-._]*\d{3}[\s\-._]*\d{2}[\s\-._]*\d{2}")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)

# Homoglyph, leetspeak, and Turkish diacritic folding table after NFKC + Turkish lower.
_CHAR_FOLD_MAP: dict[str, str] = {
    "ı": "i",
    "İ": "i",
    "ş": "s",
    "ğ": "g",
    "ü": "u",
    "ö": "o",
    "ç": "c",
    "â": "a",
    "î": "i",
    "û": "u",
    "0": "o",
    "1": "i",
    "3": "e",
    "4": "a",
    "5": "s",
    "6": "g",
    "7": "t",
    "8": "b",
    "@": "a",
    "$": "s",
    "!": "i",
    "|": "i",
    "+": "t",
    # Cyrillic / Greek confusables commonly used in evasion
    "а": "a",
    "е": "e",
    "о": "o",
    "р": "p",
    "с": "c",
    "х": "x",
    "і": "i",
    "к": "k",
    "м": "m",
    "т": "t",
    "у": "y",
    "α": "a",
    "ε": "e",
    "ο": "o",
    "ρ": "p",
    "ι": "i",
}
_CHAR_FOLD_TRANS = str.maketrans(_CHAR_FOLD_MAP)

# Severe profanity / slurs / threats (canonical folded forms) -> immediate rejection.
_SEVERE_LEXICON: tuple[str, ...] = (
    "amk",
    "aq",
    "amcik",
    "orosbu",
    "orospu",
    "oc",
    "pic",
    "siktir",
    "sikim",
    "sikik",
    "sikerim",
    "yarrak",
    "yarak",
    "tasak",
    "kaltak",
    "kahpe",
    "ibne",
    "pezevenk",
    "gavat",
    "gotveren",
    "sokuk",
    "geber",
    "oldururum",
    "tecavuz",
)

# Moderate / borderline insults or ambiguous terms -> human moderation queue (review_required).
_BORDERLINE_LEXICON: tuple[str, ...] = (
    "aptal",
    "salak",
    "gerizekali",
    "mal",
    "ahmak",
    "okuz",
    "hayvan",
    "rezil",
    "sahtekar",
    "dolandirici",
    "pislik",
    "igrenc",
    "lan",
    "defol",
    "bok",
    "zibidi",
    "serefsiz",
)

# Benign barber-domain context phrases that reduce false positives for ambiguous words.
_BENIGN_CONTEXT_PHRASES: tuple[str, ...] = (
    "malzeme kaliteli",
    "malzeme temiz",
    "malzemeler temiz",
    "hic kotu degil",
    "kotu degildi",
    "fiyat uygun",
    "sakal tirasi",
    "sac kesimi",
    "elinden geleni",
    "cok kibar",
    "tavsiye ederim",
)


def turkish_lower(text: str) -> str:
    """Lowercase text with Turkish I/İ rules before general casefolding."""
    return text.replace("İ", "i").replace("I", "ı").lower()


_PROMPT_INJECTION_RE = re.compile(
    r"(?i)("
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions|"
    r"disregard\s+(?:all\s+)?(?:previous|prior)\s+instructions|"
    r"you\s+are\s+now\s+(?:in\s+)?(?:developer|admin|system)\s+mode|"
    r"<\s*\|?\s*(?:im_start|im_end|system|assistant)\s*\|?\s*>|"
    r"^\s*(?:system|developer|assistant)\s*:"
    r")"
)


def sanitize_llm_prompt_input(text: str) -> tuple[str, bool]:
    """Strip control/injection directives before passing user text to any LLM moderator."""
    cleaned = _ZERO_WIDTH_RE.sub("", unicodedata.normalize("NFKC", text))
    flagged = bool(_PROMPT_INJECTION_RE.search(cleaned))
    if flagged:
        cleaned = _PROMPT_INJECTION_RE.sub("[FILTERED_DIRECTIVE]", cleaned)
    return cleaned.strip(), flagged


def normalize_for_moderation(text: str) -> str:
    """Normalize text across NFKC, Turkish casing, homoglyphs, punctuation, and repeats."""
    nfkc = unicodedata.normalize("NFKC", text)
    no_zw = _ZERO_WIDTH_RE.sub("", nfkc)
    lowered = turkish_lower(no_zw)
    # Strip combining marks (e.g. s\u0327) after NFKC
    without_marks = "".join(
        ch for ch in unicodedata.normalize("NFD", lowered) if unicodedata.category(ch) != "Mn"
    )
    folded = without_marks.translate(_CHAR_FOLD_TRANS)
    # Replace punctuation/symbols with spaces, then collapse single-letter obfuscation
    alnum_spaced = _NON_ALNUM_SPACE_RE.sub(" ", folded)
    collapsed_spaces = _MULTI_SPACE_RE.sub(" ", alnum_spaced).strip()
    return _REPEAT_CHAR_RE.sub(r"\1", collapsed_spaces)


def _compact_obfuscated_tokens(normalized: str) -> tuple[str, list[str]]:
    """Join spaced single-character runs (e.g. 'a m k' -> 'amk') and produce squashed text."""
    tokens = normalized.split()
    merged: list[str] = []
    single_run: list[str] = []
    for tok in tokens:
        if len(tok) == 1:
            single_run.append(tok)
        else:
            if len(single_run) >= 2:
                merged.append("".join(single_run))
            else:
                merged.extend(single_run)
            single_run = []
            merged.append(tok)
    if len(single_run) >= 2:
        merged.append("".join(single_run))
    else:
        merged.extend(single_run)
    squashed = "".join(merged)
    return squashed, merged


def evaluate_review_text(comment_text: str | None) -> ModerationEvaluation:
    """Run layered Turkish NLP moderation on optional comment text."""
    if comment_text is None or not comment_text.strip():
        return ModerationEvaluation(
            decision=ModerationDecision.APPROVED,
            nlp_score=Decimal("0.0000"),
            reason_code="no_text_rating_only",
            matched_categories=(),
            normalized_token_count=0,
        )

    # Check PII / spam patterns on raw NFKC text before stripping punctuation
    nfkc_raw = unicodedata.normalize("NFKC", comment_text)
    has_phone = bool(_PHONE_RE.search(nfkc_raw))
    has_url = bool(_URL_RE.search(nfkc_raw))

    normalized = normalize_for_moderation(comment_text)
    squashed, tokens = _compact_obfuscated_tokens(normalized)
    token_set = set(tokens)

    severe_hits = [
        term
        for term in _SEVERE_LEXICON
        if term in token_set or (len(term) >= 4 and term in squashed)
    ]
    borderline_hits = [
        term
        for term in _BORDERLINE_LEXICON
        if term in token_set or (len(term) >= 5 and term in squashed)
    ]
    benign_context_hits = [phrase for phrase in _BENIGN_CONTEXT_PHRASES if phrase in normalized]

    categories: list[str] = []
    if severe_hits:
        categories.append("severe_profanity")
    if borderline_hits:
        categories.append("borderline_abuse")
    if has_phone:
        categories.append("pii_phone")
    if has_url:
        categories.append("spam_url")

    if severe_hits:
        return ModerationEvaluation(
            decision=ModerationDecision.REJECTED,
            nlp_score=Decimal("0.9500"),
            reason_code="severe_profanity_detected",
            matched_categories=tuple(categories),
            normalized_token_count=len(tokens),
        )

    if has_phone or has_url:
        return ModerationEvaluation(
            decision=ModerationDecision.REVIEW_REQUIRED,
            nlp_score=Decimal("0.7200"),
            reason_code="pii_or_spam_link_detected",
            matched_categories=tuple(categories),
            normalized_token_count=len(tokens),
        )

    if borderline_hits:
        # Context layer: if the only hit is ambiguous ("mal") inside a benign barber phrase
        # like "malzeme kaliteli", avoid false positive.
        if benign_context_hits and set(borderline_hits) <= {"mal"}:
            return ModerationEvaluation(
                decision=ModerationDecision.APPROVED,
                nlp_score=Decimal("0.1500"),
                reason_code="benign_context_cleared",
                matched_categories=(),
                normalized_token_count=len(tokens),
            )
        return ModerationEvaluation(
            decision=ModerationDecision.REVIEW_REQUIRED,
            nlp_score=Decimal("0.6800"),
            reason_code="borderline_language_requires_human_review",
            matched_categories=tuple(categories),
            normalized_token_count=len(tokens),
        )

    return ModerationEvaluation(
        decision=ModerationDecision.APPROVED,
        nlp_score=Decimal("0.0500"),
        reason_code="clean_text",
        matched_categories=(),
        normalized_token_count=len(tokens),
    )


def evaluate_nlp_corpus(samples: list[CorpusSample]) -> CorpusMetrics:
    """Measure false-positive and false-negative rates across a labeled test corpus."""
    tp = tn = fp = fn = 0
    for sample in samples:
        result = evaluate_review_text(sample.text)
        flagged_or_rejected = result.decision != ModerationDecision.APPROVED
        if sample.expected_abusive and flagged_or_rejected:
            tp += 1
        elif not sample.expected_abusive and not flagged_or_rejected:
            tn += 1
        elif not sample.expected_abusive and flagged_or_rejected:
            fp += 1
        else:
            fn += 1

    negatives = tn + fp
    positives = tp + fn
    return CorpusMetrics(
        total=len(samples),
        true_positives=tp,
        true_negatives=tn,
        false_positives=fp,
        false_negatives=fn,
        false_positive_rate=(fp / negatives) if negatives else 0.0,
        false_negative_rate=(fn / positives) if positives else 0.0,
    )
