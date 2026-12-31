"""Portable destination names for one-way local syncs."""
import hashlib
import re
import unicodedata
from pathlib import PurePosixPath

_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_RESERVED = re.compile(r'^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)', re.I)


def portable_name(name):
    # Source components must never be interpreted as paths.
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise ValueError("Unsafe source path component")
    if any(0xD800 <= ord(char) <= 0xDFFF for char in name):
        raise ValueError("Invalid Unicode in source path")
    clean = _INVALID.sub("_", unicodedata.normalize("NFC", name)).rstrip(" .")
    if not clean:
        clean = "_"
    if _RESERVED.match(clean):
        clean = "_" + clean
    # Leave room for conflict and recovery suffixes on common filesystems.
    if clean == name and len(clean.encode("utf-8")) <= 200:
        return name
    suffix = "~" + hashlib.sha256(name.encode("utf-8", "surrogatepass")).hexdigest()[:12]
    stem, ext = (clean.rsplit(".", 1) if "." in clean and not clean.startswith(".") else (clean, ""))
    ext = "." + ext if ext and len(ext.encode("utf-8")) <= 24 else ""
    budget = 200 - len((suffix + ext).encode("utf-8"))
    stem = stem.encode("utf-8", "replace")[:budget].decode("utf-8", "ignore").rstrip(" .") or "_"
    return stem + suffix + ext


def portable_path(relative):
    if relative.startswith("/") or "\\" in relative or any(part in (".", "..") for part in relative.split("/")):
        raise ValueError("Unsafe source path")
    return "/".join(portable_name(part) for part in PurePosixPath(relative).parts)


def comparison_key(relative):
    return unicodedata.normalize("NFC", relative).casefold()
