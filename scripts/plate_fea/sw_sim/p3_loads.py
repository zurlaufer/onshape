"""Loads on P3 from the team's assembly, N, in the SOLIDWORKS part frame (x negated
against `p3_cases.py`). Run it to print them; no SOLIDWORKS needed.

Positions are component origins in `Assem_Gear Box_Intake_2026 Robot.SLDASM`, read
with `inspect_assembly.py`. They are taken as mid-face: a 1/2 in gear centred there
fits the gap between the plates with 1.55 mm on each side.
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from src.physics.motors import get_motor

BORES = {"M": (20.0, -117.008, -18.0), "A": (28.575, -82.858, -1.107), "B": (28.575, -106.4, 38.086),
         "C": (28.648, -21.61, -19.485), "D": (22.3, -11.58, 180.889)}
E = np.array([-295.71, 102.61])                  # 36T sprocket, outside P3
Z_P3, Z_INNER, Z_OUTER, Z_FAR = 311.825, 277.005, 343.175, -311.825   # plate mid-planes
Z_50T, Z_MESH2, Z_SPROCKET = 288.09, 300.74, 329.6
INCH = 25.4
R_SPROCKET_12T = 0.25 / (2 * math.sin(math.pi / 12)) * INCH            # #25 chain

ROBOT_KG = 60.0          # ASSUMED: with bumpers and battery
HIT_MPS = 3.0            # ASSUMED
STOP_M = 0.050           # ASSUMED
SHAFT_KG = 1.5           # ASSUMED: intake shaft and what is on it
AMPS = 120.0             # ASSUMED: the 2D judge's worst case, not a team current limit
DECEL = HIT_MPS ** 2 / (2 * STOP_M)
AXIAL_HIT_N = ROBOT_KG * DECEL                   # case 1a: the whole hit goes into P3
AXIAL_INERTIA_N = SHAFT_KG * DECEL               # case 1b
EDGE_HIT_N = ROBOT_KG * 9.80665 * 2              # case 3, ASSUMED factor 2 (sudden load)


def share(z, z_other):
    """Part of a load at z carried by P3 when the shaft's other plate is at z_other."""
    return (z - z_other) / (Z_P3 - z_other)


def mesh_force(pinion, gear, n_pinion, n_gear, torque_nm, sense):
    """Force on the gear, N. Operating pitch radius and pressure angle from the real
    centre distance; 20 DP, 20 deg teeth ASSUMED. sense=+1: pinion turns CCW."""
    d = np.subtract(BORES[gear][1:], BORES[pinion][1:]); c = np.linalg.norm(d)
    u = d / c; t = np.array([-u[1], u[0]]) * sense
    phi = math.acos((n_pinion + n_gear) / 40 * INCH / c * math.cos(math.radians(20)))
    ft = torque_nm * 1000 / (c * n_pinion / (n_pinion + n_gear))
    return ft * t + ft * math.tan(phi) * u


def drive(sense, amps=AMPS):
    """{bore: (fx, fy)} on P3 from the drive, by the lever rule."""
    tm = get_motor("kraken_x60").torque_at_current(amps)
    ta, tb = tm * 50 / 8, tm * 50 / 8 * 54 / 18
    f50 = mesh_force("M", "A", 8, 50, tm, sense)
    f54 = mesh_force("A", "B", 18, 54, ta, -sense)
    u = E - np.array(BORES["B"][1:]); chain = tb * 1000 / R_SPROCKET_12T * u / np.linalg.norm(u)
    a = share(Z_50T, Z_INNER) * f50 - share(Z_MESH2, Z_INNER) * f54
    b = share(Z_MESH2, Z_OUTER) * f54 + share(Z_SPROCKET, Z_OUTER) * chain
    return {"A": tuple(map(float, a)), "B": tuple(map(float, b))}


def judge2d(sense):
    """The 2D judge's worst case (p3_cases.py, 120 A + chain B-D), mirrored in x.
    Kept only to compare the two solvers on the same loads."""
    fwd = {"M": (135.8, 129.7), "A": (-647.9, -30.2), "B": (-245.9, 1042.1), "D": (758.0, -1141.6)}
    rev = {"M": (-20.7, -186.7), "A": (349.0, -218.7), "B": (-1086.4, 1547.0), "D": (758.0, -1141.6)}
    return {k: (-x, y) for k, (x, y) in (fwd if sense > 0 else rev).items()}


if __name__ == "__main__":
    print(f"shares on P3: 50T {share(Z_50T, Z_INNER):.3f}, 18T {share(Z_MESH2, Z_INNER):.3f}, "
          f"54T {share(Z_MESH2, Z_OUTER):.3f}, chain {share(Z_SPROCKET, Z_OUTER):.3f}")
    for s in (1, -1):
        for n, f in (("drive", drive(s)), ("judge2d", judge2d(s))):
            print(n, s, {k: [round(v[0]), round(v[1]), round(math.hypot(*v))] for k, v in f.items()})
    print(f"axial hit {AXIAL_HIT_N:.0f}, axial inertia {AXIAL_INERTIA_N:.0f}, edge {EDGE_HIT_N:.0f} N")
