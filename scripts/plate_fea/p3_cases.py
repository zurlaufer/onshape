"""P3 load cases from the team's own gearbox assembly (Kraken X60), and its supports.

Corrected 2026-12-30. The first version assumed 10T:50T, a chain from B to D and half of
every load on each plate. The 2026 intake assembly shows 8T:50T, a chain that leaves the
plate, and a plate that is not at mid-span, so its loads on B were up to 1.7 times too low.
"""
import math, sys
import numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, for src.physics
from src.physics.motors import get_motor
from plate_fea import Bore

BORES = {"M": Bore("M", 117.008, -18.0, 20.0), "A": Bore("A", 82.858, -1.107, 28.575),
         "B": Bore("B", 106.4, 38.086, 28.575), "C": Bore("C", 21.61, -19.485, 28.648),
         "D": Bore("D", 11.58, 180.889, 22.3)}
INCH = 25.4
# Read from the assembly 2026-12-27, in this file's frame (the team's DXF: x is negated
# against the SOLIDWORKS part). z runs along the shafts.
SPROCKET_36T = (295.71, 102.61)          # driven sprocket, on a shaft outside P3
Z_P3, Z_INNER, Z_OUTER = 311.825, 277.005, 343.175        # plate mid-planes, mm
Z_50T, Z_MESH2, Z_SPROCKET = 288.09, 300.74, 329.6        # component origins, ASSUMED mid-face
R_SPROCKET = 0.25 / (2 * math.sin(math.pi / 12)) * INCH   # 12T #25, on shaft B


def share(z, z_other):
    """Part of a load at z that P3 carries when the shaft's other bearing is at z_other
    (lever rule). Above 1 when the load overhangs P3 on the side away from that bearing."""
    return (z - z_other) / (Z_P3 - z_other)


def mesh_force(pinion, gear, n_pinion, n_gear, torque_nm, sense):
    """Force on the gear, N; the pinion gets the opposite. sense=+1: pinion turns CCW.
    20 DP, 20 deg teeth ASSUMED; operating pitch radius and pressure angle come from the
    real centre distance (8T:50T runs at 38.10 mm, not the standard 36.83)."""
    d = np.array([gear.x - pinion.x, gear.y - pinion.y]); c = np.linalg.norm(d)
    u = d / c; t = np.array([-u[1], u[0]]) * sense
    phi = math.acos((n_pinion + n_gear) / 40 * INCH / c * math.cos(math.radians(20)))
    ft = torque_nm * 1000 / (c * n_pinion / (n_pinion + n_gear))
    return ft * t + ft * math.tan(phi) * u


def cases(amps=40.0):
    """(motor torque in N m, {case: {bore: (Fx, Fy) in N on P3}}).

    Only A and B are loaded. The motor sits on the inner plate, so M has no bearing in P3;
    shafts C and D carry no drive load. The chain is always on: without it nothing
    reacts the torque on shaft B."""
    tm = get_motor("kraken_x60").torque_at_current(amps)
    ta = tm * 50 / 8; tb = ta * 54 / 18
    B = np.array([BORES["B"].x, BORES["B"].y])
    u = np.array(SPROCKET_36T) - B
    chain = tb * 1000 / R_SPROCKET * u / np.linalg.norm(u)    # ASSUMED along the centre line
    out = {}
    # fwd and rev as in scripts/plate_fea/sw_sim: fwd is CCW seen in the SOLIDWORKS part,
    # which is CW here because x is mirrored.
    for sense, label in ((-1, "fwd"), (1, "rev")):
        f50 = mesh_force(BORES["M"], BORES["A"], 8, 50, tm, sense)
        f54 = mesh_force(BORES["A"], BORES["B"], 18, 54, ta, -sense)
        a = share(Z_50T, Z_INNER) * f50 - share(Z_MESH2, Z_INNER) * f54
        b = share(Z_MESH2, Z_OUTER) * f54 + share(Z_SPROCKET, Z_OUTER) * chain
        out[f"{amps:.0f}A {label}"] = {"A": tuple(map(float, a)), "B": tuple(map(float, b))}
    return tm, out


MESHES = [("A", "B")]    # the only gear pair with both shafts carried by P3


def fixed_holes(circles):
    """Bolt holes of the bottom strip (the 2x1 tube): every 5 mm hole below y = -3."""
    return [(x, y, d) for x, y, d in circles if abs(d - 5.0) < 0.05 and y < -3]
