"""Spike: can an offline CAD kernel (build123d / OpenCascade) cross-check the
pocket template's grams, at zero API cost?

`verify_pocket_geometry.py` asks Onshape's kernel (Parasolid) whether the grams
`plate_pocket_pattern` reports are true. It spends 1 request on the evaluate
bucket (~100/day) and the main account is on 402. This script asks the same
question of a second, local kernel, and then states what that does and does not
prove.

It is a spike, not a tool: build123d is NOT in requirements.txt, and nothing
under `src/` imports it. Run it from a scratch venv:

    python -m venv /tmp/b123 && /tmp/b123/bin/pip install build123d
    /tmp/b123/bin/python scripts/spike_build123d_pocket.py

What it does, per case:
  1. Builds the plate the way `verify_pocket_geometry.py` does: a rectangle with
     one corner at the origin, rotated about the origin, extruded up.
  2. Finds the top face and boxes it two ways -- along the world axes (what
     `planeToCSys` did before 2026-11-25) and along its own straight edges,
     keeping the smallest box (what `face_dimensions.aligned_box_source` does).
  3. Lays the template's grid on the face, cuts it, and measures the volume.
  4. Compares with the template's own arithmetic (`mass_removed_g`).

Also measures what the template's docstring only estimates: the material a
real end mill leaves in the pocket corners.
"""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from build123d import (  # noqa: E402
    Align, Box, GeomType, Location, Plane, Pos, Rot, Polygon, extrude,
    RectangleRounded, Rectangle, Axis,
)
import build123d  # noqa: E402

from src.skills.templates import TEMPLATES  # noqa: E402
from src.skills.templates.plate_pocket_pattern import (  # noqa: E402
    ALUMINIUM_6061_DENSITY,
)

TEMPLATE = TEMPLATES["plate_pocket_pattern"]

#: What Onshape's kernel measured for the default case on 2026-08-09
#: (STATUS.md "First end-to-end check"): 76,835 mm3 removed from a 150 x 150 x
#: 6.35 plate, 3 x 3 pockets, 8 mm ribs, 12 mm border. Recorded, not re-measured.
ONSHAPE_RECORDED_MM3 = 76_835.0

BASE = {
    "plate_width": 150.0, "plate_length": 150.0, "plate_thickness": 6.35,
    "columns": 3, "rows": 3, "rib_width": 8.0, "border_width": 12.0,
}


def make_plate(width: float, length: float, thickness: float, rotation_deg: float):
    """Same outline order as verify_pocket_geometry._outline: corner at the
    origin, rotated about the origin, so edge 0 runs along the plate's width."""
    a = math.radians(rotation_deg)
    pts = [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))
           for x, y in ((0, 0), (width, 0), (width, length), (0, length))]
    return extrude(Polygon(*pts, align=None), amount=thickness)


def top_face(solid):
    planar = solid.faces().filter_by(GeomType.PLANE)
    return max(planar, key=lambda f: (round(f.center().Z, 6), f.area))


def box_in_frame(face, theta: float):
    """(u0, v0, uSpan, vSpan) of the face's vertices in a frame turned by theta."""
    c, s = math.cos(theta), math.sin(theta)
    us = [v.X * c + v.Y * s for v in face.vertices()]
    vs = [-v.X * s + v.Y * c for v in face.vertices()]
    return min(us), min(vs), max(us) - min(us), max(vs) - min(vs)


def aligned_frame(face):
    """Smallest box over each straight edge's direction. Strict '<', so a tie
    keeps the first edge -- the plate's width side, as in the Onshape sketch."""
    best = None
    for e in face.edges():
        if e.geom_type != GeomType.LINE:
            continue
        d = e @ 1 - e @ 0
        theta = math.atan2(d.Y, d.X)
        u0, v0, uspan, vspan = box_in_frame(face, theta)
        if best is None or uspan * vspan < best[0] - 1e-9:
            best = (uspan * vspan, theta, u0, v0, uspan, vspan)
    return best[1:]


def cut_grid(solid, frame, params, thickness, *, radius: float = 0.0):
    """Lay the template's grid on `frame` and subtract it. Returns the solid and
    the pocket size used."""
    theta, u0, v0, uspan, vspan = frame
    cols, rows = int(params["columns"]), int(params["rows"])
    rib, border = params["rib_width"], params["border_width"]
    pu = (uspan - 2 * border - (cols - 1) * rib) / cols
    pv = (vspan - 2 * border - (rows - 1) * rib) / rows
    z0 = top_face(solid).center().Z - thickness
    tools = None
    for r in range(rows):
        for c in range(cols):
            umin = u0 + border + c * (pu + rib)
            vmin = v0 + border + r * (pv + rib)
            if radius:
                sk = RectangleRounded(pu, pv, radius, align=Align.MIN)
                pocket = extrude(sk, amount=thickness)
            else:
                pocket = Box(pu, pv, thickness,
                             align=(Align.MIN, Align.MIN, Align.MIN))
            pocket = Rot(0, 0, math.degrees(theta)) * Pos(umin, vmin, z0) * pocket
            tools = pocket if tools is None else tools + pocket
    return solid - tools, (pu, pv)


def run_case(label, params, rotation, *, naive=False, radius=0.0):
    t0 = time.perf_counter()
    thickness = params["plate_thickness"]
    plate = make_plate(params["plate_width"], params["plate_length"],
                       thickness, rotation)
    face = top_face(plate)
    if naive:
        # World-axis box: the pre-2026-11-25 behaviour. (u0, v0) is the box
        # corner, and the pockets are laid on it even where the plate is not.
        u0, v0, uspan, vspan = box_in_frame(face, 0.0)
        frame = (0.0, u0, v0, uspan, vspan)
    else:
        frame = aligned_frame(face)
    before = plate.volume
    cut, (pu, pv) = cut_grid(plate, frame, params, thickness, radius=radius)
    removed = before - cut.volume
    predicted = TEMPLATE.mass_removed_g(params) / 1000.0 / ALUMINIUM_6061_DENSITY * 1e9
    return {
        "label": label, "span": (frame[3], frame[4]), "pocket": (pu, pv),
        "removed": removed, "predicted": predicted,
        "error": abs(removed - predicted) / predicted,
        "grams": removed * 1e-9 * ALUMINIUM_6061_DENSITY * 1000.0,
        "ms": (time.perf_counter() - t0) * 1000.0,
    }


def show(r):
    print(f"  {r['label']:<38} face {r['span'][0]:6.1f} x {r['span'][1]:6.1f}  "
          f"pocket {r['pocket'][0]:5.1f} x {r['pocket'][1]:5.1f}  "
          f"removed {r['removed']:9,.0f} mm3  vs template {r['predicted']:9,.0f}  "
          f"off {r['error']:7.3%}  {r['ms']:5.0f} ms")


def main() -> int:
    print(f"build123d {build123d.__version__} (OpenCascade), offline, 0 Onshape requests")
    print()
    failed = 0

    print("1. Grid arithmetic vs a second kernel (aligned box, tolerance 0.5%)")
    cases = [
        ("150x150, 0 deg", BASE, 0.0),
        ("150x150, 30 deg", BASE, 30.0),
        ("150x150, 77 deg", BASE, 77.0),
        ("150x75, 3x2, 0 deg", {**BASE, "plate_length": 75.0, "rows": 2}, 0.0),
        ("150x75, 3x2, 30 deg", {**BASE, "plate_length": 75.0, "rows": 2}, 30.0),
    ]
    for label, params, rot in cases:
        r = run_case(label, params, rot)
        show(r)
        if r["error"] > 0.005:
            failed += 1
    base0 = run_case("default", BASE, 0.0)
    print(f"  Onshape recorded for the default case: {ONSHAPE_RECORDED_MM3:,.0f} mm3; "
          f"build123d {base0['removed']:,.0f} mm3 "
          f"({abs(base0['removed'] - ONSHAPE_RECORDED_MM3) / ONSHAPE_RECORDED_MM3:.4%} apart)")
    print()

    print("2. Control: the old world-axis box on the 30 deg plate")
    print("   (STATUS.md: Onshape cut 55.0 mm pockets instead of 36.7, 40.6% off)")
    show(run_case("naive, 150x150 at 30 deg", BASE, 30.0, naive=True))
    print()

    print("3. What a real end mill leaves (the template docstring said ~13 mm2/pocket "
          "until 2026-12-17)")
    radius = 3.175
    sharp = run_case("sharp corners", BASE, 0.0)
    round_ = run_case(f"r = {radius} mm corners", BASE, 0.0, radius=radius)
    kept = round_["predicted"] - round_["removed"]
    per_pocket_mm2 = kept / BASE["plate_thickness"] / 9
    formula = (4 - math.pi) * radius ** 2
    print(f"  material kept by the corners: {kept:,.0f} mm3 over 9 pockets "
          f"= {per_pocket_mm2:.2f} mm2 per pocket")
    print(f"  (4 - pi) r^2 at r = {radius}: {formula:.2f} mm2   "
          f"| old docstring: ~13 mm2")
    print(f"  mass: sharp {sharp['grams']:.1f} g, rounded {round_['grams']:.1f} g "
          f"-> {sharp['grams'] - round_['grams']:.2f} g less actually comes off")
    print()

    print("PASSED" if not failed else f"FAILED: {failed} case(s) over tolerance")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
