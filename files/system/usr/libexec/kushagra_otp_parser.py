#!/usr/bin/env python3
"""Kushagra OS In-Memory OTP Parser & Privacy Sanitizer.

Zero disk writes, zero logging, pure in-memory extraction of 4-8 digit OTPs
from SMS and Android notifications (English, Devanagari digits, and Hindi/Hinglish
transliteration keywords) while strictly rejecting currency amounts, phone/helpline
numbers, dates, times, URLs, account/card masks, order/tracking/AWB/PNR IDs,
and postal PIN codes.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")

# Context gate: require clear OTP / verification / auth context before matching.
OTP_CONTEXT_RE = re.compile(
    r"(?:"
    r"\botp\b|"
    r"one[\s-]*time[\s-]*(?:password|passcode|pin|code)|"
    r"(?<!promo\s)(?<!coupon\s)(?<!discount\s)(?<!referral\s)(?<!postal\s)(?<!zip\s)"
    r"(?:verification|security|login|auth(?:entication)?|confirmation|2fa|mfa|signin|sign-in|secret|reset|satyapan|pusti|pushti|pramanikaran)\s*(?:code|pin|passcode|otp|sankhya)?|"
    r"(?:your|the|aapka)\s+code\b|"
    r"\bcode\s*(?:is|[:=\-])\s*(?:\d{4,8}|\d{3}\s+\d{3}|\d{2}\s+\d{2}\s+\d{2})|"
    r"\bpasscode\b|"
    r"\bmpin\b|"
    r"\bupi\s*pin\b|"
    r"\b(?:aadhaar|uidai)\s*(?:otp|verification|auth(?:entication)?|satyapan)\b|"
    r"\b(?:darj|satyapan|pusti|pushti)\b|"
    r"(?<![A-Za-z0-9])G-\d{6}(?!\d)|"
    r"ओटीपी|सत्यापन|पुष्टि|पासकोड|यूपीआई\s*पिन|एमपिन"
    r")",
    re.IGNORECASE,
)

# Mask structured non-OTP numeric tokens using same-length spaces to preserve offsets.
MASK_PATTERNS = [
    # URLs (http/https/www) - mask entire URL so embedded numeric IDs/paths are never extracted
    re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE),
    # Dates: dd/mm/yyyy, dd-mm-yyyy, yyyy-mm-dd, dd.mm.yyyy, mm/yyyy, mm/yy
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
    re.compile(r"\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b"),
    re.compile(r"\b\d{1,2}\.\d{1,2}\.\d{2,4}\b"),
    re.compile(r"\b(?:0?[1-9]|1[0-2])[/-](?:19|20)\d{2}\b"),
    re.compile(r"(?:exp(?:iry)?|valid\s*(?:thru|till|upto)|validity)\s*[:.]?\s*\d{1,2}[/-]\d{2,4}\b", re.IGNORECASE),
    re.compile(
        r"\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*[\s,]*(?:19|20)?\d{2,4}\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:on|in|year|since|copyright|©)\s+(?:19|20)\d{2}\b", re.IGNORECASE),
    # Times: hh:mm[:ss] [am/pm] or hh.mm hrs
    re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:am|pm|hrs?))?\b", re.IGNORECASE),
    re.compile(r"\b\d{1,2}\.\d{2}\s*(?:am|pm|hrs?)\b", re.IGNORECASE),
    # Currency amounts (prefix & suffix forms, Indian comma grouping, decimals)
    re.compile(r"(?:rs\.?|inr|₹|\$|usd|eur|gbp)\s*[:.]?\s*[\d,]+(?:\.\d+)?(?:/-)?", re.IGNORECASE),
    re.compile(r"\b[\d,]+(?:\.\d+)?\s*(?:/-|(?:rs\.?|inr|usd|eur|gbp))\b", re.IGNORECASE),
    re.compile(r"\b\d[\d,]*\.\d{1,2}\b"),
    re.compile(r"\b\d{1,3}(?:,\d{2,3})+\b"),
    # International / Indian phone & helpline numbers (+91..., 1800..., 1860..., 080-..., 10-digit mobiles)
    re.compile(r"(?<!\w)\+\d{1,3}[\s.-]?(?:\(\d{1,5}\)[\s.-]?)?\d[\d\s.-]{5,14}\d\b"),
    re.compile(r"\b(?:1800|1860)[\s-]?\d{3,4}(?:[\s-]?\d{3,4})?\b"),
    re.compile(r"\b0\d{2,4}[\s-]+\d{6,8}\b"),
    re.compile(r"\b0\d{2,4}-\d{5,8}\b"),
    re.compile(r"(?<!\d)[6-9]\d{4}\s+\d{5}(?!\d)"),
    re.compile(r"\b\d{9,}\b"),
    # Masked account/card numbers (A/c XX1234, Card **5678, ending in 4321, last 4 digits 4321)
    re.compile(
        r"(?:a/c|acct?|account|card|aadhaar|uid|last\s*4\s*digits?|ending(?:\s+with|\s+in)?)\s*(?:no\.?|number|id)?\s*[:#-]?\s*[xX*]{0,12}\d{4}\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b[xX*]{2,}\d{4}\b"),
    # Reference / transaction / order / tracking / AWB / PNR / ticket / helpline phone numbers
    re.compile(
        r"\b(?:ref(?:erence)?|txn|transaction|utr|rrn|order|invoice|ticket|awb|pnr|tracking|track|shipment|consignment|booking|policy|folio|consumer|loan|case|complaint|toll[\s-]*free|helpline|customer\s*care|support|contact|dial|call|mobile|phone|ph|tel)\s*(?:no\.?|number|id|#|:)?\s*[:#-]?\s*\+?[A-Za-z0-9]{0,4}[\d-]{4,}[A-Za-z0-9-]*\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:order|tracking|awb|pnr|ticket|ref(?:erence)?)\s*#?\s*\d{2,6}(?:-\d{3,8})+\b",
        re.IGNORECASE,
    ),
    # Hyphenated numeric IDs (except G-123456)
    re.compile(r"(?<!G)(?<!g)\b\d{2,6}-\d{4,10}\b"),
    # Indian postal PIN codes
    re.compile(r"\b(?:pin\s*code|pincode|postal\s*code|zip\s*code)\s*(?:is\s*)?[:#-]?\s*\d{5,6}\b", re.IGNORECASE),
    # 12-digit spaced Aadhaar numbers (and masked Aadhaar XXXX XXXX 1234)
    re.compile(r"\b(?:[xX*]{4}|\d{4})\s+(?:[xX*]{4}|\d{4})\s+\d{4}\b"),
    # Promo / coupon / discount / referral codes (prefix and suffix forms)
    re.compile(r"\b(?:promo|coupon|discount|voucher|referral)\s*code\s*[:#-]?\s*\d{4,8}\b", re.IGNORECASE),
    re.compile(r"\b\d{4,8}\s+(?:is|as)\s+(?:your|the)\s+(?:promo|coupon|discount|voucher|referral)\s*code\b", re.IGNORECASE),
]

GOOGLE_G_OTP_RE = re.compile(r"(?<![A-Za-z0-9])G-(\d{6})(?!\d)")

_KW_GROUP = (
    r"(?:"
    r"otp|one[\s-]*time[\s-]*(?:password|passcode|pin|code)|"
    r"verification\s*(?:code|pin|passcode)?|security\s*(?:code|pin)|"
    r"login\s*(?:code|pin|otp)|auth(?:entication)?\s*(?:code|pin|otp)|"
    r"confirmation\s*(?:code|pin)|passcode|mpin|upi\s*pin|"
    r"satyapan\s*(?:code|otp|sankhya)?|pusti\s*(?:code|otp)?|pushti\s*(?:code|otp)?|"
    r"ओटीपी|सत्यापन\s*(?:कोड)?|पुष्टि\s*(?:कोड)?|पासकोड|\bcode"
    r")"
)

LABELED_BEFORE_RE = re.compile(
    _KW_GROUP
    + r"(?:\s+(?:for|to|of|ke\s+liye|है|का|को)\s+[^:\n]{1,75}?)?"
    + r"\s*(?:is|hai|है|[:=\-])?\s*[:=\-]?\s*"
    + r"(?<![\d.,])(\d{4,8})(?!(?:\.\d|,\d|\d|/\d|-\d))",
    re.IGNORECASE,
)

LABELED_AFTER_RE = re.compile(
    r"(?<![\d.,])(\d{4,8})(?!(?:\.\d|,\d|\d|/\d|-\d))\s+"
    r"(?:(?:is|hai|है)\s+(?:your|the|aapka|आपका)?\s*(?:[^.\n]{0,35}?\b)?|(?:darj\s+karein|दर्ज\s+करें)\s*(?:for|as|as\s+your)?\s*)"
    + r"(?:otp|one[\s-]*time|verification\s*code|security\s*code|login\s*code|passcode|satyapan|pusti|pushti|code|ओटीपी|सत्यापन|पुष्टि|कोड)",
    re.IGNORECASE,
)

SPACED_SIX_RE = re.compile(
    _KW_GROUP + r"\s*(?:is|hai|है|[:=\-])?\s*(?<!\d)(\d{3})\s+(\d{3})(?!\s*\d)",
    re.IGNORECASE,
)

SPACED_SIX_AFTER_RE = re.compile(
    r"(?<!\d)(\d{3})\s+(\d{3})(?!\s*\d)\s+(?:is|hai|है)\s+(?:your|the|aapka|आपका)\s+"
    + r"(?:[^.\n]{0,30}?\b)?(?:one[\s-]*time[\s-]*(?:password|passcode|pin|code)|otp|verification|security|passcode|satyapan|pusti|pushti|code|ओटीपी|सत्यापन|कोड)",
    re.IGNORECASE,
)

SPACED_EIGHT_RE = re.compile(
    _KW_GROUP + r"\s*(?:is|hai|है|[:=\-])\s*(?<!\d)(\d{4})\s+(\d{4})(?!\s*\d)",
    re.IGNORECASE,
)

SPACED_TWO_TRIPLE_RE = re.compile(
    _KW_GROUP + r"\s*(?:is|hai|है|[:=\-])\s*(?<!\d)(\d{2})\s+(\d{2})\s+(\d{2})(?!\s*\d)",
    re.IGNORECASE,
)

CANDIDATE_DIGITS_RE = re.compile(r"(?<![\d.,-])(\d{4,8})(?!(?:\.\d|,\d|\d|/\d|-\d))")
KEYWORD_POS_RE = re.compile(
    r"(?:otp|one[\s-]*time|verification|security|login|auth|passcode|mpin|satyapan|pusti|pushti|darj|ओटीपी|सत्यापन|पुष्टि|पासकोड|दर्ज)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParserResult:
    """Structured in-memory OTP parse result (never persisted to disk or logged)."""

    otp: str
    masked_otp: str
    digits: int
    pattern: str
    confidence: int
    has_devanagari: bool


def mask_otp(otp: str, mask_char: str = "•") -> str:
    """Return fixed-length masked placeholder for an OTP without exposing digits."""
    if not otp:
        return ""
    return mask_char * len(otp)


def normalize_otp_text(text: str) -> tuple[str, bool]:
    """Strip zero-width characters and convert Devanagari digits to ASCII."""
    if not text or not isinstance(text, str):
        return "", False
    cleaned = ZERO_WIDTH_RE.sub("", text)
    translated = cleaned.translate(DEVANAGARI_DIGITS)
    return translated, translated != cleaned


def mask_non_otp_tokens(text: str) -> str:
    """Replace non-OTP numeric tokens (URLs, phones, currency, refs, dates, times) with spaces."""
    chars = list(text)
    for pat in MASK_PATTERNS:
        for match in pat.finditer(text):
            for idx in range(match.start(), match.end()):
                chars[idx] = " "
    return "".join(chars)


def parse_otp(text: str) -> ParserResult | None:
    """Extract a 4-8 digit OTP from an SMS or notification body strictly in-memory.

    Returns ParserResult or None if no high-confidence OTP matches.
    """
    if not text or not isinstance(text, str):
        return None

    normalized, has_devanagari = normalize_otp_text(text)
    masked = mask_non_otp_tokens(normalized)
    if not OTP_CONTEXT_RE.search(masked):
        return None

    g_match = GOOGLE_G_OTP_RE.search(masked)
    if g_match:
        code = g_match.group(1)
        return ParserResult(
            otp=code,
            masked_otp=mask_otp(code),
            digits=len(code),
            pattern="google_g_prefix",
            confidence=130,
            has_devanagari=has_devanagari,
        )

    candidates: dict[str, tuple[int, str]] = {}

    def record_candidate(code: str, score: int, pattern_tag: str) -> None:
        if len(code) < 4 or len(code) > 8 or not code.isdigit():
            return
        adj = score
        if len(code) == 4 and 1900 <= int(code) <= 2099:
            adj -= 90
        if len(code) == 6:
            adj += 20
        elif len(code) in (4, 8):
            adj += 10
        prev = candidates.get(code)
        if prev is None or adj > prev[0]:
            candidates[code] = (adj, pattern_tag)

    for m in LABELED_BEFORE_RE.finditer(masked):
        record_candidate(m.group(1), 100, "labeled_before")

    for m in LABELED_AFTER_RE.finditer(masked):
        record_candidate(m.group(1), 100, "labeled_after")

    for m in SPACED_SIX_RE.finditer(masked):
        record_candidate(m.group(1) + m.group(2), 115, "spaced_3_3")

    for m in SPACED_SIX_AFTER_RE.finditer(masked):
        record_candidate(m.group(1) + m.group(2), 115, "spaced_3_3_after")

    for m in SPACED_EIGHT_RE.finditer(masked):
        record_candidate(m.group(1) + m.group(2), 115, "spaced_4_4")

    for m in SPACED_TWO_TRIPLE_RE.finditer(masked):
        record_candidate(m.group(1) + m.group(2) + m.group(3), 115, "spaced_2_2_2")

    keyword_spans = [m.span() for m in KEYWORD_POS_RE.finditer(masked)]
    for m in CANDIDATE_DIGITS_RE.finditer(masked):
        code = m.group(1)
        pos = m.start()
        score = 20
        if keyword_spans:
            min_dist = min(min(abs(pos - s), abs(pos - e)) for s, e in keyword_spans)
            if min_dist <= 35:
                score += 45
            elif min_dist <= 80:
                score += 20
        record_candidate(code, score, "proximity")

    if not candidates:
        return None

    best_code, (best_score, best_pattern) = max(candidates.items(), key=lambda kv: kv[1][0])
    if best_score <= 0:
        return None
    return ParserResult(
        otp=best_code,
        masked_otp=mask_otp(best_code),
        digits=len(best_code),
        pattern=best_pattern,
        confidence=best_score,
        has_devanagari=has_devanagari,
    )


def extract_otp(text: str) -> str | None:
    """Extract 4-8 digit OTP string from text, or return None."""
    result = parse_otp(text)
    return result.otp if result is not None else None


def sanitize_dbus_id(raw_id: str) -> str:
    """Convert arbitrary notification ID to KDE Connect's D-Bus path safe suffix."""
    return re.sub(r"[^A-Za-z0-9_]", "_", raw_id)


def sanitize_source_label(raw_label: str) -> str:
    """Return a clean short app/device label without leaking message contents."""
    cleaned = re.sub(r"[^A-Za-z0-9 ._+-]", "", (raw_label or "").strip())
    if not cleaned:
        return "Phone"
    return cleaned[:32]
