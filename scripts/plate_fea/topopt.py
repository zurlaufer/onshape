"""Load-path layout for a gearbox plate: SIMP topology optimisation at the team's mass.

Spike, 2026-12-24. The question it answers: does a layout computed from the
loads beat the team's hand-drawn P3 at the same mass, when both are judged by
the same independent solver (plate_fea.solve_plate)?

Design domain: the plate outline minus its holes. Fixed solid (not designed):
the 5 mm border, a 5 mm web around bores and a 2.5 mm boss around bolt holes,
the widths measured on the team's P3. Objective: the sum of compliances over the
training load cases. Constraint: the team's solid area. Density filter radius
5 mm, so no rib is thinner than about the team's 5 mm.

The result is turned into a cuttable plate: contour at the level that gives the
team's area, pockets opened to the 1/4 in end mill, slivers removed.

    python -I scripts/plate_fea/topopt.py P3.dxf out_prefix
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plate_fea import E_MPA, NU, mesh_plate, plate_from_dxf, solve_plate, YIELD_MPA  # noqa: E402
from p3_cases import BORES, MESHES, cases, fixed_holes  # noqa: E402
from variants import split  # noqa: E402

THICKNESS = 6.35
END_MILL_R = 3.175


def keep_out(outline, circ, border=5.0, bore_web=5.0, bolt_boss=2.5):
    rings = [c.buffer(bore_web if c.area > math.pi * 5 ** 2 else bolt_boss, 64) for c in circ]
    return unary_union(rings + [outline.difference(outline.buffer(-border))])


def element_matrices(mesh):
    """Constant-strain triangle stiffness per element, plane stress, times thickness."""
    x, y = mesh.p
    t = mesh.t
    c = E_MPA / (1 - NU ** 2)
    D = c * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    ne = t.shape[1]
    Ke = np.zeros((ne, 6, 6))
    area = np.zeros(ne)
    for j in range(ne):
        i0, i1, i2 = t[:, j]
        b = np.array([y[i1] - y[i2], y[i2] - y[i0], y[i0] - y[i1]])
        g = np.array([x[i2] - x[i1], x[i0] - x[i2], x[i1] - x[i0]])
        A2 = (x[i1] - x[i0]) * (y[i2] - y[i0]) - (x[i2] - x[i0]) * (y[i1] - y[i0])
        B = np.zeros((3, 6))
        B[0, 0::2] = b; B[1, 1::2] = g; B[2, 0::2] = g; B[2, 1::2] = b
        B /= A2
        area[j] = A2 / 2
        Ke[j] = THICKNESS * area[j] * B.T @ D @ B
    dofs = np.zeros((ne, 6), dtype=int)
    dofs[:, 0::2] = 2 * t.T
    dofs[:, 1::2] = 2 * t.T + 1
    return Ke, area, dofs


def load_vectors(mesh, node_marker, poly, load_cases):
    """Nodal force vectors for each case, with the same cosine bearing distribution as the judge."""
    from plate_fea import _ring_of
    pts = mesh.p.T
    ring_nodes = {}
    for nd, ms in node_marker.items():
        for m in ms:
            ring_nodes.setdefault(m, []).append(nd)
    vecs = {}
    for case, loads in load_cases.items():
        f = np.zeros(2 * pts.shape[0])
        for bname, (fx, fy) in loads.items():
            b = BORES[bname]
            F = np.array([fx, fy]); mag = np.linalg.norm(F)
            if mag == 0:
                continue
            fhat = F / mag
            nds = np.array(sorted(ring_nodes[2 + _ring_of(poly, b.x, b.y, b.d)]))
            order = nds[np.argsort(np.arctan2(pts[nds, 1] - b.y, pts[nds, 0] - b.x))]
            w = np.zeros(len(order))
            for k in range(len(order)):
                a_, c_ = order[k], order[(k + 1) % len(order)]
                mid = 0.5 * (pts[a_] + pts[c_])
                rad = (mid - [b.x, b.y]) / np.linalg.norm(mid - [b.x, b.y])
                cv = max(0.0, float(rad @ fhat)); ln = np.linalg.norm(pts[a_] - pts[c_])
                w[k] += 0.5 * cv * ln; w[(k + 1) % len(order)] += 0.5 * cv * ln
            w /= w.sum()
            for nd, wk in zip(order, w):
                f[2 * nd] += F[0] * wk; f[2 * nd + 1] += F[1] * wk
        vecs[case] = f
    return vecs


def optimise(poly, circles, train, target_area, rmin=5.0, penal=3.0, iters=90, size=1.6):
    outline, circ, _ = split(poly)
    domain = outline.difference(unary_union(circ))
    mesh, node_marker = mesh_plate(domain, size)
    Ke, area, dofs = element_matrices(mesh)
    ne = len(area)
    cent = mesh.p[:, mesh.t].mean(axis=1).T
    ko = keep_out(outline, circ)
    fixed_el = np.array([ko.contains(Point(c)) for c in cent])
    # supports: nodes on the fixed bolt rings
    from plate_fea import _ring_of
    rn = {}
    for nd, ms in node_marker.items():
        for m in ms:
            rn.setdefault(m, []).append(nd)
    sup = np.concatenate([rn[2 + _ring_of(domain, *h)] for h in fixed_holes(circles)])
    bc = np.unique(np.concatenate([2 * sup, 2 * sup + 1]))
    free = np.setdiff1d(np.arange(2 * mesh.p.shape[1]), bc)
    F = load_vectors(mesh, node_marker, domain, train)
    rows = np.repeat(dofs, 6, axis=1).ravel()
    cols = np.tile(dofs, (1, 6)).ravel()
    # density filter
    tree = cKDTree(cent)
    pairs = tree.query_pairs(rmin, output_type="ndarray")
    i = np.concatenate([pairs[:, 0], pairs[:, 1], np.arange(ne)])
    j = np.concatenate([pairs[:, 1], pairs[:, 0], np.arange(ne)])
    dist = np.linalg.norm(cent[i] - cent[j], axis=1)
    H = sp.csr_matrix((np.maximum(0, rmin - dist) * area[j], (i, j)), shape=(ne, ne))
    Hs = np.asarray(H.sum(axis=1)).ravel()
    design_area = area[~fixed_el].sum()
    vf = (target_area - area[fixed_el].sum()) / design_area
    x = np.where(fixed_el, 1.0, vf)
    history = []
    for it in range(iters):
        xp = np.where(fixed_el, 1.0, (H @ x) / Hs)
        Emin = 1e-4
        scale = Emin + (1 - Emin) * xp ** penal
        K = sp.csc_matrix((np.repeat(scale, 36) * Ke.reshape(ne, 36).ravel(), (rows, cols)))
        lu = splu(K[free][:, free].tocsc())
        dc = np.zeros(ne); c = 0.0
        for f in F.values():
            u = np.zeros(len(f)); u[free] = lu.solve(f[free])
            ue = u[dofs]
            ce = np.einsum("ei,eij,ej->e", ue, Ke, ue)
            c += float(f @ u)
            dc += -penal * (1 - Emin) * xp ** (penal - 1) * ce
        dc = (H.T @ (dc / Hs))
        # optimality criteria on the design elements
        l1, l2, move = 0.0, 1e9, 0.15
        d = ~fixed_el
        while (l2 - l1) / (l1 + l2 + 1e-30) > 1e-4:
            lm = 0.5 * (l1 + l2)
            xn = x.copy()
            xn[d] = np.clip(x[d] * np.sqrt(np.maximum(1e-12, -dc[d] / (area[d] * lm))),
                            np.maximum(0.0, x[d] - move), np.minimum(1.0, x[d] + move))
            xpn = (H @ xn) / Hs
            if (xpn[d] * area[d]).sum() > vf * design_area:
                l1 = lm
            else:
                l2 = lm
        change = np.abs(xn - x).max(); x = xn
        history.append(c)
        if it > 20 and change < 0.01:
            break
    xp = np.where(fixed_el, 1.0, (H @ x) / Hs)
    return mesh, xp, history, ko, outline, circ


def to_plate(mesh, rho, target_area, outline, circ, ko):
    """Contour the density at the level that gives the target area, cuttable pockets."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.tri as mtri
    # density at nodes = area-weighted mean of adjacent elements
    nn = mesh.p.shape[1]
    acc = np.zeros(nn); cnt = np.zeros(nn)
    for k in range(3):
        np.add.at(acc, mesh.t[k], rho); np.add.at(cnt, mesh.t[k], 1)
    rn = acc / cnt
    tri = mtri.Triangulation(mesh.p[0], mesh.p[1], mesh.t.T)
    base = outline.difference(unary_union(circ))

    def plate_at(level):
        cs = plt.tricontourf(tri, rn, levels=[-1, level])
        voids = []
        for path in cs.get_paths():
            for poly_pts in path.to_polygons():
                if len(poly_pts) >= 3:
                    voids.append(Polygon(poly_pts).buffer(0))
        plt.close("all")
        v = unary_union(voids).difference(ko)
        v = v.buffer(-END_MILL_R).buffer(END_MILL_R)          # every pocket cuttable by the end mill
        g = base.difference(v)
        if g.geom_type != "Polygon":
            g = max(g.geoms, key=lambda q: q.area)
        return g

    lo, hi = 0.05, 0.95
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        g = plate_at(mid)
        if g.area > target_area:
            lo = mid
        else:
            hi = mid
    return plate_at(0.5 * (lo + hi))


def held_out_cases(tm_amps=120.0):
    """Loads the optimiser never saw: the chain to C instead of D, and a 300 N push on
    the top bore D from eight directions (an intake hit, in plane)."""
    _, c = cases(tm_amps, chain_to="C")
    out = dict(c)
    for k in range(8):
        a = 2 * math.pi * k / 8
        out[f"300 N on D @{int(math.degrees(a))}deg"] = {"D": (300 * math.cos(a), 300 * math.sin(a))}
    return out


def main():
    src, prefix = sys.argv[1], sys.argv[2]
    poly, circles = plate_from_dxf(src)
    train = {}
    for amps in (120.0,):
        _, c = cases(amps); train.update(c)
        _, c = cases(amps, chain_to="D"); train.update(c)
    target = poly.area
    mesh, rho, hist, ko, outline, circ = optimise(poly, circles, train, target)
    np.savez(prefix + "_rho.npz", p=mesh.p, t=mesh.t, rho=rho, hist=np.array(hist))
    plate = to_plate(mesh, rho, target, outline, circ, ko)
    fx = fixed_holes(circles)
    judge_train = dict(train)
    _, c40 = cases(40.0, chain_to="D"); judge_train.update(c40)
    rows = []
    for name, g in (("team original", poly), ("computed layout", plate)):
        for label, cs in (("trained cases", judge_train), ("held-out cases", held_out_cases())):
            res = solve_plate(name, g, BORES, fx, cs, MESHES, size_mm=1.5)
            worst_sf = min(YIELD_MPA / r.vm_max_mpa for r in res.values())
            worst_p99 = max(r.vm_p99_mpa for r in res.values())
            dmax = max(max(r.bore_disp_um.values()) for r in res.values())
            sep = max(max(abs(v) for v in r.mesh_sep_um.values()) for r in res.values())
            comp = sum(r.compliance for r in res.values())
            rows.append((name, label, next(iter(res.values())).mass_g, worst_sf, worst_p99, dmax, sep, comp))
    print(f"optimiser: {len(hist)} iterations, compliance {hist[0]:.1f} -> {hist[-1]:.1f}")
    print(f"{'design':16s} {'cases':15s} {'mass g':>7s} {'min SF':>7s} {'vM p99':>7s} {'bore um':>8s} {'mesh um':>8s} {'sum compl':>10s}")
    for r in rows:
        print(f"{r[0]:16s} {r[1]:15s} {r[2]:7.1f} {r[3]:7.2f} {r[4]:7.1f} {r[5]:8.1f} {r[6]:8.1f} {r[7]:10.1f}")
    # pictures
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    axes[0].tripcolor(mesh.p[0], mesh.p[1], mesh.t.T, facecolors=rho, cmap="Greys", vmin=0, vmax=1)
    axes[0].set_title("optimised density")
    for ax, (name, g) in zip(axes[1:], (("team original", poly), ("computed layout", plate))):
        xs, ys = g.exterior.xy; ax.fill(xs, ys, color="#9ab", ec="k", lw=.4)
        for r_ in g.interiors:
            xs, ys = r_.xy; ax.fill(xs, ys, color="white", ec="k", lw=.4)
        ax.set_title(f"{name}: {g.area * THICKNESS * 2.7e-3:.0f} g")
    for ax in axes:
        ax.set_aspect("equal"); ax.axis("off")
    fig.savefig(prefix + "_compare.png", dpi=120, bbox_inches="tight")
    # the computed plate as a DXF, so it can be opened in SolidWorks
    import ezdxf
    doc = ezdxf.new(units=4)
    msp = doc.modelspace()
    for ring in [plate.exterior, *plate.interiors]:
        msp.add_lwpolyline(list(ring.coords), close=True)
    doc.saveas(prefix + "_computed.dxf")


if __name__ == "__main__":
    main()
