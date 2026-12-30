"""Load-path layout for a gearbox plate: SIMP topology optimisation at the team's mass.

Spike, 2026-12-24. The question it answers: does a layout computed from the
loads beat the team's hand-drawn P3 at the same mass, when both are judged by
the same independent solver (plate_fea.solve_plate)?

Design domain: the plate outline minus its holes. Fixed solid (not designed):
the border, a web around bores and a boss around bolt holes (keep_out()).
Objective: the sum of compliances over the training load cases. Constraint: the
team's solid area. Density filter radius 5 mm, so no rib is thinner than about
the team's 5 mm.

The result is turned into a cuttable plate (to_plate()): contour at the level
that gives the team's area, pockets opened to the end mill, every island (a
bolt boss the loads do not use) tied back to the plate with a rib, so every
hole of the original survives at its diameter and position.

    python -I scripts/plate_fea/topopt.py P3.dxf out_prefix             # optimise (~5 min) + judge
    python -I scripts/plate_fea/topopt.py P3.dxf out_prefix --from-npz  # rebuild + judge from out_prefix_rho.npz
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon, Point
from shapely import set_precision
from shapely.ops import nearest_points, unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plate_fea import E_MPA, NU, mesh_plate, plate_from_dxf, solve_plate, YIELD_MPA  # noqa: E402
from p3_cases import BORES, MESHES, cases, fixed_holes  # noqa: E402  (puts the repo root on sys.path)
from variants import split  # noqa: E402
from src.skills.standards import STANDARDS  # noqa: E402

THICKNESS = 6.35
BOLT_D_MAX = 10.0        # a hole up to this diameter is a bolt hole; above it, a bore

# Team rules, from standards.toml (all are declared defaults today: the team has set none).
BORDER = STANDARDS.get("plate_pocket", "min_border_mm")          # 5.0
MIN_RIB = STANDARDS.get("plate_pocket", "min_rib_mm")            # 3.0
END_MILL_R = STANDARDS.get("plate_pocket", "end_mill_radius_mm")  # 3.175
MAX_REMOVED = STANDARDS.get("plate_pocket", "max_removed_fraction")  # 0.6
# Measured on the team's P3, not standards: its webs around bores are 5 mm (above
# gearbox_bore.min_web_mm 3 and min_edge_mm 4), its bosses around bolt holes 2.5 mm
# (no standards.toml rule covers a bolt boss), its ribs 5 mm (above min_rib_mm 3).
BORE_WEB = max(5.0, STANDARDS.get("gearbox_bore", "min_web_mm"), STANDARDS.get("gearbox_bore", "min_edge_mm"))
BOLT_BOSS = 2.5
TIE_RIB = max(5.0, MIN_RIB)


def keep_out(outline, circ, border=BORDER, bore_web=BORE_WEB, bolt_boss=BOLT_BOSS):
    """Solid that is never designed: border, a web around every bore, a boss around every bolt hole."""
    rings = [c.buffer(bore_web if _diam(c) > BOLT_D_MAX else bolt_boss, 64) for c in circ]
    return unary_union(rings + [outline.difference(outline.buffer(-border))])


def _diam(c):
    return 2 * math.sqrt(c.area / math.pi)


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
        # `triangle` returns about half its triangles clockwise (31,604 of 60,000 on
        # P3, measured), so A2 is signed. B carries 1/A2 twice, so B^T D B is fine
        # either way, but a signed area made half of the element stiffnesses and
        # filter weights negative and the first run diverged (rho -1.5e5 to 1.4e5).
        area[j] = abs(A2) / 2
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


def nodal_density(mesh, rho):
    nn = mesh.p.shape[1]
    acc = np.zeros(nn); cnt = np.zeros(nn)
    for k in range(3):
        np.add.at(acc, mesh.t[k], rho); np.add.at(cnt, mesh.t[k], 1)
    return acc / cnt


def connect(g, rib=TIE_RIB):
    """One polygon: every island joined to the largest piece by a straight rib along
    the shortest gap. The first version kept the largest piece only, and so dropped
    the bolt bosses the loads do not use (12 pieces of 59 mm2, measured)."""
    while g.geom_type != "Polygon":
        parts = sorted(g.geoms, key=lambda q: -q.area)
        main = parts[0]
        near = min(parts[1:], key=lambda q: main.distance(q))
        a_, b_ = nearest_points(main, near)
        tie = LineString([a_, b_]).buffer(rib / 2, cap_style=2).union(Point(a_).buffer(rib / 2)).union(Point(b_).buffer(rib / 2))
        g = unary_union([main, near, tie] + parts[1:])
    return g


def to_plate(mesh, rho, target_area, outline, circ, ko, rib=TIE_RIB):
    """Contour the density at the level that gives the target area; cuttable, one piece,
    every original hole kept."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.tri as mtri
    rn = nodal_density(mesh, rho)
    tri = mtri.Triangulation(mesh.p[0], mesh.p[1], mesh.t.T)
    holes = unary_union(circ)
    base = outline.difference(holes)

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
        g = connect(base.difference(v), rib)
        # the ties may leave void corners the end mill cannot reach: open the voids again
        # (this only adds material, so the plate stays in one piece)
        v = outline.difference(g).difference(holes).buffer(-END_MILL_R).buffer(END_MILL_R)
        g = base.difference(v)
        # no material thinner than min_rib_mm, except the keep-outs themselves (the
        # team's own 2.5 mm bolt bosses); then join again and open the voids again
        g = unary_union([g.buffer(-MIN_RIB / 2).buffer(MIN_RIB / 2), ko.intersection(base)]).intersection(base)
        g = connect(g, rib)
        v = outline.difference(g).difference(holes).buffer(-END_MILL_R).buffer(END_MILL_R)
        g = connect(base.difference(v), rib)
        # snap to 0.01 mm and drop vertices within 0.05 mm of the line: the tie/boss junctions left near-duplicate vertices, which meshed
        # into zero-area triangles and a 3e6 MPa "peak" at (39.1, 92.8) (measured)
        g = set_precision(g, 0.01).simplify(0.05)
        if g.geom_type != "Polygon":
            g = connect(g, rib)
        return g

    lo, hi = 0.05, 0.95
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if plate_at(mid).area > target_area:
            lo = mid
        else:
            hi = mid
    g = plate_at(0.5 * (lo + hi))
    for c in circ:   # the judge finds holes by ring; check here so a loss is caught at the source
        if not any(Polygon(r).symmetric_difference(c).area < 0.05 * c.area for r in g.interiors):
            raise ValueError(f"to_plate lost the hole of {_diam(c):.1f} mm at ({c.centroid.x:.1f}, {c.centroid.y:.1f})")
    return g


def standards_report(g, outline, circ):
    """standards.toml compliance of a plate, measured on its geometry."""
    pockets = [Polygon(r) for r in g.interiors
               if not any(Polygon(r).symmetric_difference(c).area < 0.05 * c.area for c in circ)]
    pk = unary_union(pockets) if pockets else Polygon()
    bores = [c for c in circ if _diam(c) > BOLT_D_MAX]
    bolts = [c for c in circ if _diam(c) <= BOLT_D_MAX]
    full = outline.difference(unary_union(circ)).area
    thin = g.difference(g.buffer(-MIN_RIB / 2).buffer(MIN_RIB / 2, join_style="mitre"))
    sharp = pk.difference(pk.buffer(-END_MILL_R).buffer(END_MILL_R)) if pockets else Polygon()
    return {
        "pockets": len(pockets),
        "removed fraction": 1 - g.area / full,
        "border mm": pk.distance(outline.exterior) if pockets else math.inf,
        "bore web mm": min(pk.distance(Polygon(b.exterior).exterior) for b in bores) if pockets else math.inf,
        "bolt boss mm": min(pk.distance(Polygon(b.exterior).exterior) for b in bolts) if pockets else math.inf,
        # material that does not survive an opening by a disc of min_rib: thinner than the rule
        "thin < min_rib mm2": thin.area,
        # pocket area a disc of the end mill cannot reach: corners tighter than the cutter
        "uncuttable mm2": sharp.area,
    }


TRAINED = "trained: 120 A, 300 N on D"


def push(bore, deg, newtons=300.0):
    """An in-plane intake hit on one bore; 300 N is ASSUMED."""
    a = math.radians(deg)
    return {f"{newtons:.0f} N on {bore} @{deg}deg": {bore: (newtons * math.cos(a), newtons * math.sin(a))}}


def training_cases():
    """The drive at 120 A, plus a push on D. The drive puts nothing on D, so without
    the push the optimiser has no reason to connect it."""
    return {**cases(120.0)[1], **push("D", 0), **push("D", 90)}


def held_out_cases():
    """Loads the optimiser never saw: diagonal pushes on D, and pushes on C. The opposite
    directions are left out: the model is linear, so they stress the plate nearly equally."""
    return {**push("D", 45), **push("D", 135), **push("C", 0), **push("C", 45), **push("C", 90), **push("C", 135)}


def summarise(res):
    worst = min(res, key=lambda k: YIELD_MPA / res[k].vm_max_mpa)
    return {
        "mass g": next(iter(res.values())).mass_g,
        "min SF": YIELD_MPA / res[worst].vm_max_mpa,
        "worst case": worst,
        "vM max": res[worst].vm_max_mpa,
        "vM p99": max(r.vm_p99_mpa for r in res.values()),
        "bore um": max(max(r.bore_disp_um.values()) for r in res.values()),
        "mesh um": max(max(abs(v) for v in r.mesh_sep_um.values()) for r in res.values()),
    }


def main():
    src, prefix = sys.argv[1], sys.argv[2]
    poly, circles = plate_from_dxf(src)
    outline, circ, _ = split(poly)
    ko = keep_out(outline, circ)
    target = poly.area
    if "--from-npz" in sys.argv:
        from types import SimpleNamespace
        d = np.load(prefix + "_rho.npz")
        mesh, rho, hist = SimpleNamespace(p=d["p"], t=d["t"]), d["rho"], list(d["hist"])
    else:
        mesh, rho, hist, ko, outline, circ = optimise(poly, circles, training_cases(), target)
        np.savez(prefix + "_rho.npz", p=mesh.p, t=mesh.t, rho=rho, hist=np.array(hist))
    plate = to_plate(mesh, rho, target, outline, circ, ko)
    fx = fixed_holes(circles)
    print(f"optimiser: {len(hist)} iterations, compliance {hist[0]:.4f} -> {hist[-1]:.4f}; "
          f"density {rho.min():.2f}..{rho.max():.2f}")
    judged = {}
    sets = {TRAINED: training_cases(),
            "drive only: 120 A": cases(120.0)[1],
            "held out": held_out_cases()}
    for name, g in (("team P3", poly), ("computed", plate)):
        for label, cs in sets.items():
            judged[name, label] = summarise(solve_plate(name, g, BORES, fx, cs, MESHES, size_mm=1.5))
    print(f"{'design':10s} {'cases':32s} {'mass g':>7s} {'min SF':>7s} {'vM max':>7s} {'vM p99':>7s} "
          f"{'bore um':>8s} {'mesh um':>8s}  worst case")
    for (name, label), r in judged.items():
        print(f"{name:10s} {label:32s} {r['mass g']:7.1f} {r['min SF']:7.2f} {r['vM max']:7.1f} {r['vM p99']:7.1f} "
              f"{r['bore um']:8.2f} {r['mesh um']:8.2f}  {r['worst case']}")
    print("standards.toml (all declared defaults; the team has set none):"
          f" border >= {BORDER}, min rib {MIN_RIB}, end mill r {END_MILL_R}, max removed {MAX_REMOVED}")
    for name, g in (("team P3", poly), ("computed", plate)):
        rep = standards_report(g, outline, circ)
        print(f"  {name:10s} " + ", ".join(f"{k} {v:.2f}" if isinstance(v, float) else f"{k} {v}" for k, v in rep.items()))
    # pictures
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(14, 6))
    axes[0].tripcolor(mesh.p[0], mesh.p[1], mesh.t.T, facecolors=np.clip(rho, 0, 1), cmap="Greys", vmin=0, vmax=1)
    axes[0].set_title("optimised density (120 A drive + push on D)")
    held = "held out"
    for ax, (name, g) in zip(axes[1:], (("team P3", poly), ("computed", plate))):
        xs, ys = g.exterior.xy; ax.fill(xs, ys, color="#9ab", ec="k", lw=.4)
        for r_ in g.interiors:
            xs, ys = r_.xy; ax.fill(xs, ys, color="white", ec="k", lw=.4)
        t, h = judged[name, TRAINED], judged[name, held]
        ax.set_title(f"{name}: {t['mass g']:.0f} g at 1/4 in\nSF {t['min SF']:.2f} trained, {h['min SF']:.2f} held out")
    for ax in axes:
        ax.set_aspect("equal"); ax.axis("off")
    fig.savefig(prefix + "_compare.png", dpi=90, bbox_inches="tight")
    # the computed plate as a DXF, so it can be opened in SolidWorks
    import ezdxf
    doc = ezdxf.new(units=4)
    msp = doc.modelspace()
    for ring in [plate.exterior, *plate.interiors]:
        msp.add_lwpolyline(list(ring.coords), close=True)
    doc.saveas(prefix + "_computed.dxf")
    return judged, plate


if __name__ == "__main__":
    main()
