"""A 3D-printed spacer for FRC hex shaft: STL for the slicer, STEP for CAD.

    /tmp/b123/bin/python scripts/print_hex_spacer.py --length 6.35 --od 25.4 --clearance 0.3

Needs build123d, which is NOT in requirements.txt (nothing under `src/` uses a
CAD kernel; see the 2026-12-17 spike in STATUS.md). Install it in a scratch
venv: `python -m venv /tmp/b123 && /tmp/b123/bin/pip install build123d`.
The bore arithmetic below imports nothing heavy, so tests run without it.

Writes to `scripts/_out/` (gitignored) unless `--out` says otherwise.

**`--clearance` has no default, on purpose.** It is how much larger than the
shaft the printed bore is drawn, and the right value depends on the printer,
the nozzle and the filament. A number chosen here would be the invented shop
rule CLAUDE.md forbids. 0.2-0.4 mm is the usual range to start a test print
from, not a measured value: print a 3 mm slice, try it on real shaft, adjust.

**Check the OD against what it touches.** A spacer beside a bearing must bear
on the inner race only. One that reaches the outer race or the seal drags,
and nothing in this script knows the bearing.

Prints flat on an end face: the bore is vertical, so no overhang and no
support. The chamfers ease the shaft in and hide elephant's foot.
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.physics.geartrain import HEX_ACROSS_FLATS_MM, MM_PER_INCH  # noqa: E402

#: Across flats of each FRC hex size. Physical facts, not settable. 1/2 in is
#: the one geartrain.py already carries, imported rather than retyped.
HEX_SIZES_MM = {
    "1/2": HEX_ACROSS_FLATS_MM,
    "3/8": 0.375 * MM_PER_INCH,
}

#: Thinnest wall past the hex corners this script will draw: three perimeters
#: of a 0.4 mm nozzle. Below that the slicer leaves gaps and the corners split.
MIN_WALL_MM = 1.2

DEFAULT_OUT = Path(__file__).resolve().parent / "_out"


@dataclass(frozen=True)
class Bore:
    across_flats: float
    across_corners: float
    wall_at_corners: float
    wall_at_flats: float


def bore_for(hex_af: float, clearance: float, od: float) -> Bore:
    """The printed bore, and the wall it leaves. Refuses a wall too thin to print."""
    if clearance < 0:
        raise ValueError(f"clearance {clearance:g} mm is negative: the shaft would not fit")
    af = hex_af + clearance
    circumradius = af / 2 / math.cos(math.radians(30))
    bore = Bore(across_flats=af, across_corners=2 * circumradius,
                wall_at_corners=od / 2 - circumradius,
                wall_at_flats=(od - af) / 2)
    if bore.wall_at_corners < MIN_WALL_MM:
        raise ValueError(
            f"a {od:g} mm OD leaves {bore.wall_at_corners:.2f} mm past the hex "
            f"corners (bore {bore.across_corners:.2f} mm across corners); "
            f"at least {MIN_WALL_MM:g} mm is needed to print. Increase --od.")
    return bore


def build(length: float, od: float, bore: Bore, edge_chamfer: float):
    from build123d import Axis, Circle, RegularPolygon, chamfer, extrude

    profile = (Circle(od / 2)
               - RegularPolygon(bore.across_corners / 2, 6, major_radius=True))
    part = extrude(profile, amount=length)
    by_z = part.edges().group_by(Axis.Z)
    return chamfer(by_z[0] + by_z[-1], edge_chamfer)


def measured_across_flats(part) -> float:
    """Read back off the solid: twice the distance to the nearest flat bore face."""
    flats = [f for f in part.faces()
             if f.geom_type.name == "PLANE" and abs(f.normal_at().Z) < 1e-6]
    return 2 * min(math.hypot(f.center().X, f.center().Y) for f in flats)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--length", type=float, required=True, help="mm")
    ap.add_argument("--od", type=float, required=True, help="outside diameter, mm")
    ap.add_argument("--clearance", type=float, required=True,
                    help="added to across flats, mm; tune for your printer")
    ap.add_argument("--hex", choices=sorted(HEX_SIZES_MM), default="1/2")
    ap.add_argument("--chamfer", type=float, default=0.5, help="mm")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args()

    try:
        bore = bore_for(HEX_SIZES_MM[a.hex], a.clearance, a.od)
    except ValueError as exc:
        print(f"refused: {exc}")
        return 1
    try:
        part = build(a.length, a.od, bore, a.chamfer)
    except ImportError:
        print("build123d is not installed; see this script's docstring.")
        return 1

    from build123d import export_step, export_stl

    a.out.mkdir(parents=True, exist_ok=True)
    name = f"hex_spacer_{a.hex.replace('/', '-')}in_{a.length:g}L_{a.od:g}OD_{a.clearance:g}c"
    stl, step = a.out / f"{name}.stl", a.out / f"{name}.step"
    export_stl(part, str(stl))
    export_step(part, str(step))

    print(f"bore across flats: drawn {bore.across_flats:.3f} mm, "
          f"measured on the solid {measured_across_flats(part):.3f} mm")
    print(f"wall: {bore.wall_at_corners:.2f} mm at the hex corners, "
          f"{bore.wall_at_flats:.2f} mm at the flats")
    print(f"volume {part.volume:.0f} mm3 (solid PLA at 1.24 g/cm3: "
          f"{part.volume * 1.24e-3:.1f} g; infill makes the print lighter)")
    print(f"clearance {a.clearance:g} mm is yours, not measured: test-fit a slice first")
    print(f"wrote {stl}")
    print(f"wrote {step}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
