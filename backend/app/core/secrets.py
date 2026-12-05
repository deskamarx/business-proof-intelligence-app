"""Protection for user-configured API keys.

Windows uses DPAPI.  Other platforms (Linux cloud, Android/Chaquopy) use a
portable authenticated stream cipher keyed by a random per-install secret.  The
key file is created next to the database with owner-only permissions, so a
copied database alone does not expose the secret.  Secrets are never logged.
"""
from __future__ import annotations

import base64
import ctypes
import hashlib
import hmac
import os
import sys
from ctypes import wintypes
from pathlib import Path

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

IS_WINDOWS = sys.platform == "win32"
DPAPI_PREFIX = "dpapi:"
PORTABLE_PREFIX = "bpi1:"


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data: bytes) -> DATA_BLOB:
    buffer = ctypes.create_string_buffer(data, len(data))
    return DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))


def _blob_bytes(blob: DATA_BLOB) -> bytes:
    return ctypes.string_at(blob.pbData, blob.cbData)


def _key_path() -> Path:
    directory = Path(settings.database_dir)
    directory.mkdir(parents=True, exist_ok=True)
    return directory / ".bpi_secret_key"


def _load_key() -> bytes:
    path = _key_path()
    try:
        key = path.read_bytes()
    except FileNotFoundError:
        key = b""
    if len(key) == 32:
        return key
    key = os.urandom(32)
    path.write_bytes(key)
    try:
        os.chmod(path, 0o600)
    except OSError:  # pragma: no cover - some Android volumes
        pass
    return key


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    output = bytearray()
    counter = 0
    while len(output) < length:
        output.extend(hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest())
        counter += 1
    return bytes(output[:length])


def _protect_portable(secret: str) -> str:
    key = _load_key()
    nonce = os.urandom(16)
    data = secret.encode("utf-8")
    cipher = bytes(a ^ b for a, b in zip(data, _keystream(key, nonce, len(data))))
    tag = hmac.new(key, b"tag" + nonce + cipher, hashlib.sha256).digest()[:16]
    return PORTABLE_PREFIX + base64.b64encode(nonce + tag + cipher).decode("ascii")


def _unprotect_portable(value: str) -> str:
    raw = base64.b64decode(value[len(PORTABLE_PREFIX):])
    nonce, tag, cipher = raw[:16], raw[16:32], raw[32:]
    key = _load_key()
    expected = hmac.new(key, b"tag" + nonce + cipher, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, expected):
        logger.error("Stored secret failed its integrity check")
        return ""
    data = bytes(a ^ b for a, b in zip(cipher, _keystream(key, nonce, len(cipher))))
    return data.decode("utf-8")


def protect(secret: str) -> str:
    if not secret:
        return ""
    if not IS_WINDOWS:
        return _protect_portable(secret)
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        blob_in = _blob(secret.encode("utf-8"))
        blob_out = DATA_BLOB()
        if not crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
        ):
            raise ctypes.WinError()
        encrypted = _blob_bytes(blob_out)
        kernel32.LocalFree(blob_out.pbData)
        return DPAPI_PREFIX + base64.b64encode(encrypted).decode("ascii")
    except Exception as exc:
        logger.error("DPAPI encryption failed: %s", exc)
        raise


def unprotect(value: str) -> str:
    if not value:
        return ""
    if value.startswith(PORTABLE_PREFIX):
        try:
            return _unprotect_portable(value)
        except Exception as exc:
            logger.error("Portable decryption failed: %s", exc)
            return ""
    if not value.startswith(DPAPI_PREFIX):
        return value
    if not IS_WINDOWS:
        return ""
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        raw = base64.b64decode(value[len(DPAPI_PREFIX):])
        blob_in = _blob(raw)
        blob_out = DATA_BLOB()
        if not crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
        ):
            raise ctypes.WinError()
        decrypted = _blob_bytes(blob_out)
        kernel32.LocalFree(blob_out.pbData)
        return decrypted.decode("utf-8")
    except Exception as exc:
        logger.error("DPAPI decryption failed: %s", exc)
        return ""
