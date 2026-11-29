"""JSON snapshot read that permits Windows atomic replacement while open."""
import ctypes,json
from pathlib import Path
K=ctypes.WinDLL('kernel32',use_last_error=True)
K.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_void_p];K.CreateFileW.restype=ctypes.c_void_p
K.ReadFile.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_ulong,ctypes.POINTER(ctypes.c_ulong),ctypes.c_void_p];K.ReadFile.restype=ctypes.c_int
K.CloseHandle.argtypes=[ctypes.c_void_p];K.CloseHandle.restype=ctypes.c_int
def open_shared(path,share=7):
    h=K.CreateFileW(str(Path(path).resolve()),0x80000000,share,None,3,0x80,None)
    if h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    return h
def shared_load(path):
    h=open_shared(path);parts=[]
    try:
        while True:
            buf=ctypes.create_string_buffer(65536);n=ctypes.c_ulong()
            if not K.ReadFile(h,buf,len(buf),ctypes.byref(n),None):raise ctypes.WinError(ctypes.get_last_error())
            if not n.value:break
            parts.append(buf.raw[:n.value])
    finally:K.CloseHandle(h)
    return json.loads(b''.join(parts).decode('utf8'))
