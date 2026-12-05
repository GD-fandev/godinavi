"""Language identifiers shared by settings, OCR, and data catalogs."""
import ctypes
import locale

UI_LANGUAGES = ("KR", "JP", "EN", "ZH")
LOCALE_BY_UI = {"KR": "ko", "JP": "ja", "EN": "en", "ZH": "zh-TW"}


def language_badge(code):
    """Keep saved language identifiers stable while displaying the region label."""
    return "TW" if code == "ZH" else str(code)


def ui_language_for_tag(tag):
    parts = str(tag).lower().replace("_", "-").split("-")
    if parts[0] == "zh" and ("hant" in parts or ("hans" not in parts and any(p in parts for p in ("tw", "hk", "mo", "cht")))):
        return "ZH"
    return {"ko": "KR", "ja": "JP"}.get(parts[0], "EN")


def detect_ui_language():
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        tag = locale.windows_locale.get(langid, "")
        if tag:
            return ui_language_for_tag(tag)
        buffer = ctypes.create_unicode_buffer(85)
        ctypes.windll.kernel32.GetUserDefaultLocaleName(buffer, len(buffer))
        return ui_language_for_tag(buffer.value)
    except (AttributeError, OSError):
        return ui_language_for_tag(locale.getlocale()[0] or "en")
