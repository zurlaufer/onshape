"""P3 load cases from the team's own parts (Kraken X60, 20 DP gears), and its supports."""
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
R_PINION_1 = 10 / 40 * INCH      # ASSUMED 10T:50T, 20 DP: the only pair with a 50T that gives the measured 1.500 in
R_PINION_2 = 18 / 40 * INCH      # 18T:54T, 20 DP: parts in the folder, measured 1.800 in
R_SPROCKET = 0.25 / (2 * math.sin(math.pi / 12)) * INCH   # 12T #25
PA = math.radians(20)
SHARE = 0.5                       # ASSUMED: each shaft is carried equally by the two side plates

def _unit(a, b):
    v = np.array([b.x - a.x, b.y - a.y]); return v / np.linalg.norm(v)

def mesh_forces(pinion, gear, torque_pinion_nm, r_pinion_mm, sense):
    """Force on the gear shaft and on the pinion shaft, N. sense=+1: pinion turns CCW."""
    u = _unit(pinion, gear); t = np.array([-u[1], u[0]]) * sense
    ft = torque_pinion_nm * 1000 / r_pinion_mm
    on_gear = ft * t + ft * math.tan(PA) * u
    return on_gear, -on_gear

def cases(amps=40.0, chain_to=None):
    tm = get_motor("kraken_x60").torque_at_current(amps)
    out = {}
    for sense, label in ((1, "fwd"), (-1, "rev")):
        f = {k: np.zeros(2) for k in BORES}
        g, p = mesh_forces(BORES["M"], BORES["A"], tm, R_PINION_1, sense); f["A"] += g; f["M"] += p
        g, p = mesh_forces(BORES["A"], BORES["B"], tm * 5, R_PINION_2, -sense); f["B"] += g; f["A"] += p
        if chain_to:
            tension = tm * 15 * 1000 / R_SPROCKET
            u = _unit(BORES["B"], BORES[chain_to]); f["B"] += tension * u; f[chain_to] -= tension * u
        out[f"{amps:.0f}A {label}" + (f" +chain B-{chain_to}" if chain_to else "")] = \
            {k: tuple(SHARE * v) for k, v in f.items() if np.linalg.norm(v) > 0}
    return tm, out

MESHES = [("M", "A"), ("A", "B")]

def fixed_holes(circles):
    """Bolt holes of the bottom strip (the 2x1 tube): every 5 mm hole below y = -3."""
    return [(x, y, d) for x, y, d in circles if abs(d - 5.0) < 0.05 and y < -3]
