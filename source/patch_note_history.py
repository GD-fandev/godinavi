"""Optional translated history without changing the contract used by old clients."""
import copy
import json
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, urlunsplit

from v2_contracts import validate_history


def translated_history_url(url):
    parts = urlsplit(url)
    path = PurePosixPath(parts.path)
    return urlunsplit(parts._replace(path=str(path.with_name(path.stem + "-i18n" + path.suffix))))


def merge_translations(history, translated):
    result = copy.deepcopy(validate_history(history))
    translations = {entry["id"]: entry for entry in validate_history(translated)["entries"]}
    for entry in result["entries"]:
        source = translations.get(entry["id"])
        if source and source["version"] == entry["version"]:
            for code in ("TW", "ZH"):
                if code in source["changes"]:
                    entry["changes"][code] = source["changes"][code]
    return result


def legacy_history(history):
    result = copy.deepcopy(validate_history(history))
    for entry in result["entries"]:
        entry["changes"] = {code: entry["changes"][code] for code in ("KR", "JP", "EN")}
    return result


def load_local_history(path):
    path = Path(path)
    history = validate_history(json.loads(path.read_text(encoding="utf-8-sig")))
    translated = path.with_name(path.stem + "-i18n" + path.suffix)
    if translated.is_file():
        history = merge_translations(history, json.loads(translated.read_text(encoding="utf-8-sig")))
    return history


def fetch_history(url, fetcher, timeout=15):
    history = validate_history(fetcher(url, timeout=timeout))
    try:
        return merge_translations(history, fetcher(translated_history_url(url), timeout=min(timeout, 3)))
    except (OSError, ValueError, RuntimeError):
        # Missing/unavailable translations must never block the actual update.
        return history
