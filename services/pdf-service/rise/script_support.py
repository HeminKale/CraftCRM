"""CJK (Chinese / Japanese / Korean) text support for the PDF generators.

The generators draw text with PyMuPDF's built-in Times fonts, which have no CJK
glyphs, so CJK characters used to be silently dropped. This module:

* detects CJK characters by Unicode range (``has_cjk``)
* splits a line into Latin / CJK runs (``split_runs``)
* measures width script-aware (``ScriptFont`` - a drop-in for ``fitz.Font``)
* draws mixed lines, using an embedded CJK font for the CJK runs only
  (``insert_mixed_text``)
* lets Chinese/Japanese text wrap (they have no spaces) (``prepare_cjk_text``)

Text without CJK characters follows exactly the same code path as before.
"""
import re
import fitz

# Characters that need a CJK font
_CJK_RE = re.compile(
    "[\u1100-\u11ff"          # Hangul Jamo
    "\u2e80-\u2fdf"           # CJK radicals
    "\u3000-\u303f"           # CJK punctuation
    "\u3040-\u30ff"           # Hiragana, Katakana
    "\u3100-\u312f"           # Bopomofo
    "\u3130-\u318f"           # Hangul compatibility Jamo
    "\u31f0-\u31ff"           # Katakana extensions
    "\u3200-\u32ff"           # Enclosed CJK
    "\u3400-\u4dbf"           # CJK extension A
    "\u4e00-\u9fff"           # CJK unified ideographs
    "\uac00-\ud7af"           # Hangul syllables
    "\uf900-\ufaff"           # CJK compatibility ideographs
    "\uff00-\uffef"           # Full-width forms
    "\U00020000-\U0002fa1f]"  # CJK extensions B..F, compatibility supplement
)

# Characters that can be broken after / before each other (no spaces between words).
# Hangul is excluded: Korean separates words with real spaces.
_IDEO = (
    "\u2e80-\u2fdf\u3000-\u303f\u3040-\u30ff\u3100-\u312f\u31f0-\u31ff"
    "\u3200-\u32ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef"
    "\U00020000-\U0002fa1f"
)
_IDEO_PAIR = re.compile(f"(?<=[{_IDEO}])(?=[{_IDEO}])")
_SPACE_BETWEEN_IDEO = re.compile(f"(?<=[{_IDEO}]) +(?=[{_IDEO}])")

CJK_FONT_ALIAS = "CJKFallback"
_cjk_font = None
_used_cjk = False   # set when a CJK glyph was actually drawn (used to decide on subsetting)


def has_cjk(text) -> bool:
    return bool(text) and bool(_CJK_RE.search(str(text)))


def prepare_cjk_text(text):
    """Insert a space between adjacent Chinese/Japanese characters so the existing
    word-based wrapping can break lines between them. The spaces are removed again
    when the text is measured and drawn, so they never show up on the certificate."""
    if not isinstance(text, str) or not has_cjk(text):
        return text
    return _IDEO_PAIR.sub(" ", text.replace("\r\n", "\n"))


def normalize_cjk_text(text):
    """Public: remove the helper spaces again (for QR codes, logs, warnings)."""
    return _normalize(text) if isinstance(text, str) else text


def _normalize(text: str) -> str:
    """Drop the helper spaces that sit between two Chinese/Japanese characters."""
    return _SPACE_BETWEEN_IDEO.sub("", text).replace("\r", "")


def split_runs(text: str):
    """[(is_cjk, run), ...] - consecutive characters of the same kind."""
    runs = []
    for ch in text:
        is_cjk = bool(_CJK_RE.match(ch))
        if runs and runs[-1][0] == is_cjk:
            runs[-1][1] += ch
        else:
            runs.append([is_cjk, ch])
    return [(k, r) for k, r in runs]


def get_cjk_font():
    global _cjk_font
    if _cjk_font is None:
        _cjk_font = fitz.Font("cjk")
    return _cjk_font


class ScriptFont:
    """Drop-in for ``fitz.Font(fontname=...)`` whose ``text_length`` also understands CJK."""

    def __init__(self, *args, **kwargs):
        self._font = fitz.Font(*args, **kwargs)

    def text_length(self, text, fontsize=11, *args, **kwargs):
        if not has_cjk(text):
            return self._font.text_length(text, fontsize, *args, **kwargs)
        text = _normalize(text)
        total = 0.0
        cjk = get_cjk_font()
        for is_cjk, run in split_runs(text):
            font = cjk if is_cjk else self._font
            total += font.text_length(run, fontsize)
        return total

    def __getattr__(self, name):          # everything else behaves like fitz.Font
        return getattr(self._font, name)


def _ensure_cjk_font(page):
    page.insert_font(fontname=CJK_FONT_ALIAS, fontbuffer=get_cjk_font().buffer)


def insert_mixed_text(page, position, text, latin_inserter, **kwargs):
    """Draw a line that contains CJK. Latin runs go through ``latin_inserter`` (the
    caller's normal text function), CJK runs use the embedded CJK font."""
    global _used_cjk
    text = _normalize(text)
    x, y = position
    fontsize = kwargs.get("fontsize", 11)
    fontname = kwargs.get("fontname") or "Times-Roman"
    try:
        latin_font = fitz.Font(fontname=fontname)
    except Exception:
        latin_font = fitz.Font(fontname="Times-Roman")
    bold = "bold" in str(fontname).lower()
    cjk = get_cjk_font()
    for is_cjk, run in split_runs(text):
        if is_cjk:
            _ensure_cjk_font(page)
            kw = dict(kwargs)
            kw["fontname"] = CJK_FONT_ALIAS
            kw.pop("fontfile", None)
            if bold:  # the CJK font has a single weight: fake bold with a thin outline
                kw["render_mode"] = 2
                kw["border_width"] = 0.04  # relative to the font size (PyMuPDF scales it)
            page.insert_text((x, y), run, **kw)
            _used_cjk = True
            x += cjk.text_length(run, fontsize)
        else:
            if run:
                latin_inserter(page, (x, y), run, **kwargs)
            x += latin_font.text_length(run, fontsize)


def finalize_document(doc):
    """Shrink the embedded CJK font to the glyphs actually used (full font is ~3.7 MB)."""
    global _used_cjk
    if not _used_cjk:
        return
    _used_cjk = False
    try:
        doc.subset_fonts()
    except Exception as e:  # missing fontTools etc. - the PDF is still valid, just larger
        print(f"⚠️ [CJK] Font subsetting skipped: {e}")
