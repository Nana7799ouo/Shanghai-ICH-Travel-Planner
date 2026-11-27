"""Backend-only AMap key, protected for the current Windows user with DPAPI.

No key values or authenticated request URLs should enter logs or plan snapshots.
ENT205_AMAP_WEB_KEY provides an optional deployment override.
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
from pathlib import Path
from ctypes import wintypes

KEY_PATH = Path(__file__).resolve().parents[2] / 'data' / 'database' / 'amap-credentials.json'


class _Blob(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_ubyte))]


def _crypt(data: bytes, protect: bool) -> bytes:
    if os.name != 'nt':
        raise OSError('DPAPI requires Windows; configure the environment override on other platforms')
    crypt32 = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    buffer = ctypes.create_string_buffer(data)
    incoming = _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    outgoing = _Blob()
    method = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    method.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p,
                       ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob)]
    method.restype = wintypes.BOOL
    # CRYPTPROTECT_UI_FORBIDDEN avoids an interactive OS prompt.
    if not method(ctypes.byref(incoming), None, None, None, None, 1, ctypes.byref(outgoing)):
        raise OSError('Local credential protection failed')
    try:
        return ctypes.string_at(outgoing.pbData, outgoing.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(outgoing.pbData, ctypes.c_void_p))


def _valid(key):
    return isinstance(key, str) and len(key) == 32 and all(c in '0123456789abcdefABCDEF' for c in key)


def get_key() -> str | None:
    override = os.getenv('ENT205_AMAP_WEB_KEY')
    if override is not None:
        return override.strip() if _valid(override.strip()) else None
    try:
        if KEY_PATH.stat().st_size > 16384:
            return None
        record = json.loads(KEY_PATH.read_text(encoding='utf-8'))
        if record.get('version') != 1 or record.get('protection') != 'windows-dpapi-current-user':
            return None
        key = _crypt(base64.b64decode(record['protected_key'], validate=True), False).decode('utf-8')
        return key if _valid(key) else None
    except (OSError, ValueError, KeyError, TypeError, UnicodeError):
        return None


def save_key(key: str) -> None:
    if not _valid(key):
        raise ValueError('Expected a 32-character hexadecimal Web Service key')
    record = dict(version=1, protection='windows-dpapi-current-user',
                  protected_key=base64.b64encode(_crypt(key.encode('utf-8'), True)).decode('ascii'))
    KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
    KEY_PATH.write_text(json.dumps(record), encoding='utf-8')


if __name__ == '__main__':
    from getpass import getpass
    save_key(getpass('AMap Web Service key (hidden): ').strip())
    print('AMap credential configured locally.')
