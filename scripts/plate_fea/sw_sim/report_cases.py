"""Turn the solved load sets into the brief's table: stress, safety factor, bore
displacement and tilt, per case and mesh. Offline; needs only numpy.

    python report_cases.py RESULTS_DIR 4 2

"peak" is the highest nodal von Mises anywhere. "away" leaves out nodes within one
plate thickness of a fixed bolt hole or of a loaded face, where a fixed edge or the
load itself makes the value depend on the mesh. Safety factors use yield 275 MPa.
"""
import math
import os
import sys

import numpy as np

import p3_loads as L

YIELD = 275.0            # 6061-T6 (SS), SOLIDWORKS library; the material is ASSUMED
T = 6.35
R_EDGE = 32.3 / 2        # outer arc over bore D, where the edge hit is applied


def cases():
    """{case: ({set: factor}, bores or 'edge' the load acts on)}"""
    hit, inert, edge = (v / 1000 for v in (L.AXIAL_HIT_N, L.AXIAL_INERTIA_N, L.EDGE_HIT_N))
    out = {
        "1a axial hit 5400 N at D": ({"axial_D": hit}, "D"),
        "1a axial hit 5400 N at C": ({"axial_C": hit}, "C"),
        "1b axial inertia 135 N at D": ({"axial_D": inert}, "D"),
        "1b axial inertia 135 N at C": ({"axial_C": inert}, "C"),
        "2 radial 1000 N x at D": ({"radial_D_x": 1}, "D"),
        "2 radial 1000 N y at D": ({"radial_D_y": 1}, "D"),
        "2 radial 1000 N x at C": ({"radial_C_x": 1}, "C"),
        "2 radial 1000 N y at C": ({"radial_C_y": 1}, "C"),
        "3 edge hit 1177 N": ({"edge": edge}, ("edge",)),
        "drive 120 A fwd": ({"drive_fwd": 1}, "AB"),
        "drive 120 A rev": ({"drive_rev": 1}, "AB"),
        "2D judge loads fwd": ({"judge_fwd": 1}, "MABD"),
        "2D judge loads rev": ({"judge_rev": 1}, "MABD"),
    }
    # The axial force can push or pull; both signs are run against the drive load.
    for d in ("fwd", "rev"):
        for sg, w in ((1, "push"), (-1, "pull")):
            out[f"4b drive {d} + 135 N {w}"] = ({f"drive_{d}": 1, "axial_D": sg * inert}, "ABD")
            out[f"4a drive {d} + 5400 N {w}"] = ({f"drive_{d}": 1, "axial_D": sg * hit}, "ABD")
            out[f"4b with 2D judge loads {d} + 135 N {w}"] = ({f"judge_{d}": 1, "axial_D": sg * inert}, "MABD")
    for name in [n for n in out if n[:2] in ("1a", "1b", "3 ", "dr", "4a", "4b") and "at C" not in n and "judge" not in n]:
        f, where = out[name]
        out[name + ", top held"] = ({k + "_held": v for k, v in f.items()}, where)
    return out


def von_mises(s):
    x, y, z, a, b, c = s.T
    return np.sqrt(0.5 * ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) + 3 * (a * a + b * b + c * c))


def bolt_holes(xyz):
    """Fixed-hole centres (x, y), read from `p3_bolts.txt` (written by run_cases.py)."""
    return np.loadtxt(os.path.join(sys.argv[1], "p3_bolts.txt"))


def evaluate(data, factors, where):
    first = data[next(iter(factors))]
    xyz = first["xyz"]
    s = sum(f * data[k]["s"] for k, f in factors.items())
    u = sum(f * data[k]["u"] for k, f in factors.items())
    vm = von_mises(s)
    keep = np.ones(len(xyz), bool)
    for x, y in bolt_holes(xyz):
        keep &= np.hypot(xyz[:, 0] - x, xyz[:, 1] - y) > 2.5 + T
    if next(iter(factors)).endswith("_held"):
        for x in (35.163, 55.163, 75.163):
            keep &= np.hypot(xyz[:, 0] - x, xyz[:, 1] - 161.709) > 2.5 + T
    for b in where:
        if b == "edge":
            _, x, y = L.BORES["D"]
            r = np.hypot(xyz[:, 0] - x, xyz[:, 1] - y)
            keep &= ~((np.abs(r - R_EDGE) < T) & (xyz[:, 1] > y - 5))
        else:
            d, x, y = L.BORES[b]
            keep &= np.hypot(xyz[:, 0] - x, xyz[:, 1] - y) > d / 2 + T
    i = int(vm.argmax()); j = int(np.where(keep, vm, -1).argmax())
    bores = {}
    for name, (d, x, y) in L.BORES.items():
        on = np.abs(np.hypot(xyz[:, 0] - x, xyz[:, 1] - y) - d / 2) < 0.02
        p = xyz[on]
        fit, *_ = np.linalg.lstsq(np.c_[np.ones(on.sum()), p[:, 0] - x, p[:, 1] - y], u[on][:, 2], rcond=None)
        bores[name] = (fit[0], math.degrees(math.hypot(fit[1], fit[2])), *u[on][:, :2].mean(0))
    return dict(peak=vm[i], at=xyz[i], away=vm[j], away_at=xyz[j], umax=np.linalg.norm(u, axis=1).max(), bores=bores)


def load(d, mesh):
    out = {}
    names = {k for f, _ in cases().values() for k in f}
    for n in names:
        p = f"{d}/{mesh}mm_{n}.npz"
        if os.path.exists(p):
            z = np.load(p); out[n] = {k: z[k] for k in ("xyz", "s", "vm", "u")}
            if np.abs(von_mises(out[n]["s"]) - out[n]["vm"]).max() > 0.01 * out[n]["vm"].max():
                raise SystemExit(f"{p}: stress columns are not (Sx Sy Sz Txy Tyz Txz)")
    coords = [v["xyz"] for v in out.values()]
    if any(c.shape != coords[0].shape or np.abs(c - coords[0]).max() > 1e-6 for c in coords):
        raise SystemExit("meshes differ between sets; they cannot be added")
    return out


if __name__ == "__main__":
    d, meshes = sys.argv[1], sys.argv[2:]
    data = {m: load(d, m) for m in meshes}
    for m in meshes:
        print(f"mesh {m} mm: {len(next(iter(data[m].values()))['xyz'])} nodes")
    print("| case | mesh | peak MPa (x, y) | SF | away MPa (x, y) | SF | max move mm | D: uz mm, tilt deg |")
    print("|---|---|---|---|---|---|---|---|")
    for name, (f, where) in cases().items():
        for m in meshes:
            if not all(k in data[m] for k in f):
                continue
            r = evaluate(data[m], f, where); b = r["bores"]["D"]
            print(f"| {name} | {m} | {r['peak']:.0f} ({r['at'][0]:.0f}, {r['at'][1]:.0f}) | {YIELD/r['peak']:.2f} | "
                  f"{r['away']:.0f} ({r['away_at'][0]:.0f}, {r['away_at'][1]:.0f}) | {YIELD/r['away']:.2f} | "
                  f"{r['umax']:.2f} | {b[0]:.3f}, {b[1]:.2f} |")
    m = meshes[-1]
    print(f"\nBore movement at {m} mm: uz mm / tilt deg / in-plane mm")
    for name, (f, where) in cases().items():
        if all(k in data[m] for k in f):
            r = evaluate(data[m], f, where)
            print(f"  {name:32}", "  ".join(f"{k} {v[0]:+.3f}/{v[1]:.2f}/{math.hypot(v[2], v[3]):.3f}" for k, v in r["bores"].items()))
