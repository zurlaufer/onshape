"""Solve P3's load sets in SOLIDWORKS Simulation; save every node's stress and displacement.

    python run_cases.py P3_COPY.SLDPRT OUT_DIR MESH_MM [set ...]

One static study per load set, each written to OUT_DIR/<mesh>mm_<set>.npz as soon as
it is solved; sets already on disk are skipped, so a crash costs one study. Loads of
fixed direction are linear, so report_cases.py scales and adds them; bearing loads at
different angles are not, so each drive direction is its own set. Every study is
rejected unless its reactions balance the applied load.
"""
import math
import os
import sys
import time

import numpy as np

import p3_loads as L
from simlib import C, MATERIAL, MM, Plate, Study, as_cw, fresh_open
from swcom import app

UNIT = 1000.0            # N; every unit set is stored per 1000 N
SOLVE_Z = 10.0           # N; out-of-plane sets are solved at 10 N and scaled up. At 1000 N the
                         # plate moves 43 mm and SOLIDWORKS stops on its large-displacement check.
SETS = {
    "axial_D": ("axial", "D"), "axial_C": ("axial", "C"),
    "edge": ("edge", None),
    "drive_fwd": ("bores", L.drive(1)), "drive_rev": ("bores", L.drive(-1)),
    "judge_fwd": ("bores", L.judge2d(1)), "judge_rev": ("bores", L.judge2d(-1)),
    "radial_D_x": ("bores", {"D": (UNIT, 0.0)}), "radial_D_y": ("bores", {"D": (0.0, UNIT)}),
    "radial_C_x": ("bores", {"C": (UNIT, 0.0)}), "radial_C_y": ("bores", {"C": (0.0, UNIT)}),
}
# "_held": also fixes the three holes at y = 161.7, where a 25x25x60 tube stub bolts on. The
# files do not show what the stub joins, so the real support lies between the two variants.
HELD = [(35.163, 161.709), (55.163, 161.709), (75.163, 161.709)]
SETS.update({f"{k}_held": SETS[k] for k in ("axial_D", "edge", "drive_fwd", "drive_rev")})


def edge_faces(plate):
    """The outer arc over bore D: the free edge farthest from the bolts."""
    top = plate.box[4]
    fs = [f for f, d, x, y in plate.cylinders()
          if abs(d - 32.3) < 0.05 and abs(y - L.BORES["D"][2]) < 0.05 and abs(plate.face_box(f)[4] - top) < 0.05]
    if len(fs) != 1:
        raise RuntimeError(f"expected one top edge face, found {len(fs)}")
    return fs


def apply(st, plate, kind, arg):
    """Put the set's loads on the study; return the applied resultant (N)."""
    if kind == "axial":
        st.force_z(plate.hole_faces(*L.BORES[arg]), SOLVE_Z)
        return np.array([0, 0, SOLVE_Z])
    if kind == "edge":
        st.force_z(edge_faces(plate), SOLVE_Z)
        return np.array([0, 0, SOLVE_Z])
    tot = np.zeros(3)
    for bore, (fx, fy) in arg.items():
        st.bearing(*L.BORES[bore], fx, fy)
        tot += (fx, fy, 0)
    return tot


def main(path, out, mesh_mm, names):
    os.makedirs(out, exist_ok=True)
    todo = [n for n in names or SETS if not os.path.exists(f"{out}/{mesh_mm:g}mm_{n}.npz")]
    sw = app()
    try:
        t = time.time(); doc = fresh_open(sw, path); plate = Plate(doc)
        bolts = [f for f, d, x, y in plate.cylinders() if abs(d - 5.0) < 0.05 and y < -3]
        assert len(bolts) == 19
        np.savetxt(f"{out}/p3_bolts.txt", [(x, y) for f, d, x, y in plate.cylinders()
                                           if abs(d - 5.0) < 0.05 and y < -3], fmt="%.4f")
        print(f"opened {time.time()-t:.0f}s; to do: {todo}", flush=True)
        for name in todo:
            t = time.time()
            fixed = bolts + [f for x, y in HELD for f in plate.hole_faces(5.0, x, y)] if name.endswith("_held") else bolts
            st = Study(sw, doc, plate, f"{name}_{mesh_mm:g}".replace(".", "p"), fixed)
            if name == todo[0]:
                print("material", MATERIAL, st.material, flush=True)
            applied = apply(st, plate, *SETS[name])
            nn, ne = st.mesh(mesh_mm)
            t1 = time.time(); res = st.run(); solve = time.time() - t1
            rf, _ = res.GetReactionForcesAndMoments(1, None, C.swsForceUnitNOrNm)
            react = np.array([math.fsum(rf[i::9]) for i in (1, 2, 3)])
            # Relative to the forces, not their sum: the 2D judge's loads add up to zero.
            size = SOLVE_Z if SETS[name][0] != "bores" else sum(math.hypot(*f) for f in SETS[name][1].values())
            if np.abs(react + applied).max() > 0.01 * size:
                raise RuntimeError(f"{name}: reactions {react} do not balance {applied}")
            s, e1 = res.GetStress(0, 1, None, C.swsStrengthUnitNewtonPerSquareMillimeter)
            u, e2 = res.GetTranslationalDisplacement(1, None, C.swsLinearUnitMillimeters)
            xyz = np.array(as_cw(st.st.Mesh, "ICWMesh").GetNodes()).reshape(nn, -1)
            s, u = np.array(s).reshape(nn, -1), np.array(u).reshape(nn, -1)
            if e1 or e2 or s.shape[1] != 12 or not (xyz[:, 0] == s[:, 0]).all() or not (u[:, 0] == s[:, 0]).all():
                raise RuntimeError(f"{name}: unexpected results {e1} {e2} {s.shape} {u.shape}")
            k = UNIT / SOLVE_Z if SETS[name][0] in ("axial", "edge") else 1.0
            s[:, 1:] *= k; u[:, 1:] *= k; applied, react = applied * k, react * k
            np.savez_compressed(f"{out}/{mesh_mm:g}mm_{name}.npz", xyz=xyz[:, 1:4] * MM, s=s[:, 1:7],
                                vm=s[:, 10], u=u[:, 1:4], applied=applied, react=react, elements=ne)
            print(f"{name:11} nodes {nn} elem {ne} vm max {s[:, 10].max():8.2f} MPa  u max "
                  f"{np.linalg.norm(u[:, 1:4], axis=1).max():.4f} mm  solve {solve:.0f}s total {time.time()-t:.0f}s", flush=True)
    finally:
        sw.CommandInProgress = False


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4:])
