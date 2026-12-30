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

import ctypes

import pythoncom
import win32com.client
from win32com.client import gencache

# (GUID, major, minor) as makepy generated them for SOLIDWORKS 2026.
_SLDWORKS = ("{83A33D31-27C5-11CE-BFD4-00400513BB57}", 34, 0)
_SWCONST = ("{4687F359-55D0-4CD3-B6CF-2EB42C11F989}", 34, 0)
_COSWORKS = ("{B5697F4F-C68A-4685-A7B8-478AF05EF605}", 19, 0)

sw_mod = gencache.GetModuleForTypelib(_SLDWORKS[0], 0, _SLDWORKS[1], _SLDWORKS[2])
const = gencache.GetModuleForTypelib(_SWCONST[0], 0, _SWCONST[1], _SWCONST[2]).constants
cw_mod = gencache.GetModuleForTypelib(_COSWORKS[0], 0, _COSWORKS[1], _COSWORKS[2])


class _ByName:
    """IDispatch proxy that finds every member by NAME in the live object.

    The dispids in cosworks.tlb are not the ones the running Simulation answers to
    (measured, 2026 SP5.4: BearingLoadBeginEdit is 5 in the library and 12 live), so
    makepy's fixed numbers can call the wrong method. The library still supplies the
    argument types; only the number is looked up again."""

    def __init__(self, ole, names: dict, label: str):
        self._ole, self._names, self._label, self._ids = ole, names, label, {}

    def _id(self, tlb_id):
        if tlb_id not in self._ids:
            live = self._ole.GetIDsOfNames(self._names[tlb_id])
            if live != tlb_id:
                mismatches.add((self._label, self._names[tlb_id], tlb_id, live))
            self._ids[tlb_id] = live
        return self._ids[tlb_id]

    def InvokeTypes(self, dispid, *a):
        return self._ole.InvokeTypes(self._id(dispid), *a)

    def Invoke(self, dispid, *a):
        return self._ole.Invoke(self._id(dispid), *a)

    def __getattr__(self, k):
        return getattr(self._ole, k)


mismatches: set = set()   # (interface, member, id in the library, live id)
_names: dict = {}


def _tlb_names(interface: str) -> dict:
    if not _names:
        lib = pythoncom.LoadRegTypeLib(_COSWORKS[0], _COSWORKS[1], _COSWORKS[2], 0)
        for i in range(lib.GetTypeInfoCount()):
            info = lib.GetTypeInfo(i)
            members = _names.setdefault(lib.GetDocumentation(i)[0], {})
            for k in range(info.GetTypeAttr().cFuncs):
                memid = info.GetFuncDesc(k).memid
                members[memid] = info.GetNames(memid)[0]
    return _names[interface]


def _ole(obj):
    while hasattr(obj, "_oleobj_"):
        obj = obj._oleobj_
    return obj._ole if isinstance(obj, _ByName) else obj


def as_sw(obj, interface: str):
    """Wrap a COM object as a sldworks.tlb interface, e.g. 'IModelDoc2'."""
    return None if obj is None else getattr(sw_mod, interface)(_ole(obj))


def as_cw(obj, interface: str):
    """Wrap a COM object as a cosworks.tlb interface, e.g. 'ICWStudy', called by name."""
    if obj is None:
        return None
    w = getattr(cw_mod, interface)(_ole(obj))
    w.__dict__["_oleobj_"] = _ByName(_ole(obj), _tlb_names(interface), interface)
    return w


def app():
    # Keep Windows awake while this process lives (ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
    # the PC slept 3 idle minutes into a run and "solved" took 12 hours.
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        raw = win32com.client.GetActiveObject("SldWorks.Application")
    except pythoncom.com_error:
        raw = win32com.client.Dispatch("SldWorks.Application")
    sw = as_sw(raw, "ISldWorks")
    sw.Visible = True
    # Without this every out-of-process call waits for SOLIDWORKS to go idle,
    # about 0.1 s each: reading P3's 365 faces took 40 s and looked like a hang.
    sw.CommandInProgress = True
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
