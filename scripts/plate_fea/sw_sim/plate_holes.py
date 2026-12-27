"""Holes of the plate-like bodies in a (copied) multibody part.

For each body whose thinnest box side is the given thickness: its box per
axis, and every cylindrical face as (diameter, centre) in mm. Used to find
P3 among the gearbox bodies and to put the 2D judge's bores on its faces.

    python scripts/plate_fea/sw_sim/plate_holes.py C:/path/to/copy.SLDPRT [6.35]
"""
import sys
from collections import defaultdict

from swcom import app, as_sw, open_part

SW_SOLID_BODY = 0


def holes(body):
    """{(d, cx, cy, cz)} for each cylinder of the body, mm, de-duplicated."""
    out = set()
    for f in body.GetFaces() or ():
        s = as_sw(as_sw(f, "IFace2").GetSurface(), "ISurface")
        if s.IsCylinder():
            p = s.CylinderParams  # origin xyz, axis xyz, radius (m)
            out.add((round(2000 * p[6], 3), round(1000 * p[0], 3),
                     round(1000 * p[1], 3), round(1000 * p[2], 3),
                     tuple(round(a, 3) for a in p[3:6])))
    return sorted(out)


def main(path: str, t_mm: float) -> None:
    sw = app()
    doc = open_part(sw, path)
    for raw in as_sw(doc, "IPartDoc").GetBodies2(SW_SOLID_BODY, True) or ():
        b = as_sw(raw, "IBody2")
        box = b.GetBodyBox()
        size = [round((box[i + 3] - box[i]) * 1000, 2) for i in range(3)]
        if abs(min(size) - t_mm) > 0.05:
            continue
        vol = b.GetMassProperties(2700.0)[3] * 1e9
        print(f"\n{b.Name}: size xyz={size} min=({box[0]*1000:.2f},{box[1]*1000:.2f},"
              f"{box[2]*1000:.2f}) vol={vol:.0f} mm3 = {vol*2.70e-3:.1f} g at 2.70 g/cm3")
        by_d = defaultdict(list)
        for d, x, y, z, ax in holes(b):
            by_d[d].append((x, y, z, ax))
        for d in sorted(by_d):
            pts = by_d[d]
            print(f"  d={d:7.3f} x{len(pts)}: " + "; ".join(f"({x},{y},{z})" for x, y, z, _ in pts[:25]))


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 6.35)
