"""Thin COM helpers for driving SOLIDWORKS and SOLIDWORKS Simulation (pywin32).

Attaches to the running SOLIDWORKS if there is one, otherwise starts it. Every
script here works on a copy in a local scratch folder; nothing saves to the
team Drive. Lengths from the API are metres; we report millimetres.

Early binding is required. Late binding turns argument-less methods into
properties (GetFirstDocument came back as None), and the running SOLIDWORKS
does not expose type info, so `gencache.EnsureDispatch` refuses it (measured,
SOLIDWORKS 2026 SP5). We load the generated modules by type-library GUID and
wrap each object in the interface we know it is. One-time setup:

    python -m win32com.client.makepy "<SW>/sldworks.tlb"
    python -m win32com.client.makepy "<SW>/swconst.tlb"
    python -m win32com.client.makepy "<SW>/Simulation/cosworks.tlb"
"""
from __future__ import annotations

import pythoncom
import win32com.client
from win32com.client import VARIANT, gencache

# (GUID, major, minor) as makepy generated them for SOLIDWORKS 2026.
_SLDWORKS = ("{83A33D31-27C5-11CE-BFD4-00400513BB57}", 34, 0)
_SWCONST = ("{4687F359-55D0-4CD3-B6CF-2EB42C11F989}", 34, 0)
_COSWORKS = ("{B5697F4F-C68A-4685-A7B8-478AF05EF605}", 19, 0)

sw_mod = gencache.GetModuleForTypelib(_SLDWORKS[0], 0, _SLDWORKS[1], _SLDWORKS[2])
const = gencache.GetModuleForTypelib(_SWCONST[0], 0, _SWCONST[1], _SWCONST[2]).constants
cw_mod = gencache.GetModuleForTypelib(_COSWORKS[0], 0, _COSWORKS[1], _COSWORKS[2])


def byref_int(v: int = 0) -> VARIANT:
    return VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, v)


def _ole(obj):
    return getattr(obj, "_oleobj_", obj)


def as_sw(obj, interface: str):
    """Wrap a COM object as a sldworks.tlb interface, e.g. 'IModelDoc2'."""
    return None if obj is None else getattr(sw_mod, interface)(_ole(obj))


def as_cw(obj, interface: str):
    """Wrap a COM object as a cosworks.tlb interface, e.g. 'ICWStudy'."""
    return None if obj is None else getattr(cw_mod, interface)(_ole(obj))


def app():
    try:
        raw = win32com.client.GetActiveObject("SldWorks.Application")
    except pythoncom.com_error:
        raw = win32com.client.Dispatch("SldWorks.Application")
    sw = as_sw(raw, "ISldWorks")
    sw.Visible = True
    return sw


def open_part(sw, path: str):
    # Early binding returns ByRef outputs as a tuple: (doc, errors, warnings).
    path = str(path).replace("/", "\\")
    doc, err, warn = sw.OpenDoc6(path, const.swDocPART, const.swOpenDocOptions_Silent, "", 0, 0)
    if doc is None:
        raise RuntimeError(f"OpenDoc6 failed: errors={err} warnings={warn}")
    return as_sw(doc, "IModelDoc2")


def open_documents(sw) -> list[str]:
    out, d = [], as_sw(sw.GetFirstDocument(), "IModelDoc2")
    while d is not None:
        out.append(d.GetPathName() or d.GetTitle())
        d = as_sw(d.GetNext(), "IModelDoc2")
    return out
