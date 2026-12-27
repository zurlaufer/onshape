"""List an assembly's components with their position, even when files are missing.

Opened silently and read-only: a missing referenced part still has a name, a
stored path and a transform, which is enough to tell where a gear or sprocket
sits along a shaft. Prints mm, in the assembly frame.

    python scripts/plate_fea/sw_sim/inspect_assembly.py COPY.SLDASM
"""
import sys

from swcom import app, as_sw, const


def main(path: str) -> None:
    sw = app()
    path = path.replace("/", "\\")
    doc, err, warn = sw.OpenDoc6(path, const.swDocASSEMBLY,
                                 const.swOpenDocOptions_Silent | const.swOpenDocOptions_ReadOnly,
                                 "", 0, 0)
    print(f"OpenDoc6 errors={err} warnings={warn}")
    if doc is None:
        raise SystemExit("could not open")
    asm = as_sw(doc, "IAssemblyDoc")
    comps = [as_sw(c, "IComponent2") for c in asm.GetComponents(False) or ()]
    print(len(comps), "components")
    for c in sorted(comps, key=lambda c: c.Name2):
        t = c.Transform2
        org = tuple(round(v * 1000, 2) for v in as_sw(t, "IMathTransform").ArrayData[9:12]) if t else None
        box = None
        try:
            b = c.GetBox(False, False)
            if b:
                box = [round(v * 1000, 1) for v in b]
        except Exception:
            pass
        print(f"  {c.Name2:55} supp={c.GetSuppression2()} org={org} box={box}\n"
              f"      {c.GetPathName()}")


if __name__ == "__main__":
    main(sys.argv[1])
