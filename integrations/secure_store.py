"""Windows DPAPI protection for locally cached provider credentials."""
from __future__ import annotations
import ctypes
import os
from ctypes import wintypes

class _Blob(ctypes.Structure):
    _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_byte))]

def _make_blob(data: bytes):
    buffer=ctypes.create_string_buffer(data)
    return _Blob(len(data),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_byte))),buffer

def protect(data: bytes) -> bytes:
    if os.name != "nt": raise RuntimeError("Credential protection requires Windows DPAPI.")
    crypt32=ctypes.WinDLL("crypt32",use_last_error=True); kernel32=ctypes.WinDLL("kernel32",use_last_error=True)
    source,keepalive=_make_blob(data); target=_Blob()
    crypt32.CryptProtectData.argtypes=[ctypes.POINTER(_Blob),wintypes.LPCWSTR,ctypes.POINTER(_Blob),wintypes.LPVOID,wintypes.LPVOID,wintypes.DWORD,ctypes.POINTER(_Blob)]
    crypt32.CryptProtectData.restype=wintypes.BOOL
    if not crypt32.CryptProtectData(ctypes.byref(source),"Arcana integration token",None,None,None,0,ctypes.byref(target)):
        raise RuntimeError("Windows could not protect the integration token.")
    try:return ctypes.string_at(target.pbData,target.cbData)
    finally:kernel32.LocalFree(target.pbData)

def unprotect(data: bytes) -> bytes:
    if os.name != "nt": raise RuntimeError("Credential protection requires Windows DPAPI.")
    crypt32=ctypes.WinDLL("crypt32",use_last_error=True); kernel32=ctypes.WinDLL("kernel32",use_last_error=True)
    source,keepalive=_make_blob(data); target=_Blob()
    crypt32.CryptUnprotectData.argtypes=[ctypes.POINTER(_Blob),ctypes.POINTER(wintypes.LPWSTR),ctypes.POINTER(_Blob),wintypes.LPVOID,wintypes.LPVOID,wintypes.DWORD,ctypes.POINTER(_Blob)]
    crypt32.CryptUnprotectData.restype=wintypes.BOOL
    if not crypt32.CryptUnprotectData(ctypes.byref(source),None,None,None,None,0,ctypes.byref(target)):
        raise RuntimeError("Windows could not unlock the saved integration token.")
    try:return ctypes.string_at(target.pbData,target.cbData)
    finally:kernel32.LocalFree(target.pbData)
