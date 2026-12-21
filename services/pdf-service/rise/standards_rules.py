"""Business rules that depend on the ISO standard named on a certificate.

Kept in one place so every endpoint (certificate, soft copy, printable, JSON)
applies exactly the same rule.
"""
import re

# Standards that must always be issued on the NON-accredited template
# (no IAF logo), even when the Accreditation column says "yes".
# 20001 is included because clients type ISO/IEC 20000-1 as "20001" too.
_ALWAYS_NON_ACCREDITED = ("20000", "20001", "22301")

# Standards where the Extra Line (e.g. food category) is mandatory.
_EXTRA_LINE_REQUIRED = {
    "22000": "ISO 22000",
    "27001": "ISO/IEC 27001",
}


def _digits(iso_text: str) -> str:
    return re.sub(r"\s+", "", iso_text or "")


def is_always_non_accredited(iso_text: str) -> bool:
    text = _digits(iso_text)
    return any(code in text for code in _ALWAYS_NON_ACCREDITED)


def apply_accreditation_override(values: dict, accreditation: str) -> str:
    """Return the effective accreditation ("no" for forced standards).

    Also writes it back into ``values`` because the PDF generators read
    ``values["Accreditation"]`` for text positioning.
    """
    if is_always_non_accredited(values.get("ISO Standard", "")):
        if (accreditation or "").strip().lower() != "no":
            print(f"[RULES] Forcing non-accredited template for "
                  f"'{values.get('ISO Standard', '')}'")
        values["Accreditation"] = "no"
        return "no"
    return accreditation


def missing_required_extra_line(iso_text: str, extra_line: str) -> str:
    """Return the standard name if Extra Line is required but empty, else ''."""
    text = _digits(iso_text)
    for code, name in _EXTRA_LINE_REQUIRED.items():
        if code in text and not (extra_line or "").strip():
            return name
    return ""
