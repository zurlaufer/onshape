"""Independent 2D plane-stress judge for gearbox plates.

Reads a plate outline (DXF or a shapely polygon), meshes it with `triangle`,
solves linear plane stress with scikit-fem (P1), and reports mass, bore
displacements, gear-mesh separation and von Mises stress.

Loads are bearing pressures on bores (cosine distribution over the half the
force pushes into); fixed supports are whole bolt-hole rings. Same loads and
supports for every design, so the ranking does not depend on the thickness
or on the absolute load, only on the layout.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import triangle as tr
from shapely.geometry import Polygon, Point
from shapely import segmentize
from skfem import Basis, ElementTriP1, ElementVector, MeshTri, asm, condense, solve
from skfem.models.elasticity import linear_elasticity

E_MPA = 68_900.0         # 6061-T6, MatWeb / ASM
NU = 0.33
RHO_G_MM3 = 2.70e-3
YIELD_MPA = 276.0


def plate_from_dxf(path: str) -> tuple[Polygon, list[tuple[float, float, float]]]:
    """The plate as one polygon with holes, plus every DXF circle (x, y, d)."""
    import ezdxf
    from ezdxf import path as ezpath
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union
    from shapely import set_precision
    msp = ezdxf.readfile(path).modelspace()
    segs, circles = [], []
    for e in msp:
        if e.dxftype() == "CIRCLE":
            circles.append((e.dxf.center.x, e.dxf.center.y, 2 * e.dxf.radius))
        if e.dxftype() in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE", "SPLINE", "ELLIPSE"):
            p = ezpath.make_path(e)
            pts = [(round(v.x, 2), round(v.y, 2)) for v in p.flattening(0.01)]
            if len(pts) >= 2:
                segs.append(LineString(pts))
    merged = set_precision(unary_union(segs), 0.02)
    polys = sorted(polygonize(merged), key=lambda p: -p.area)
    return polys[0], circles


@dataclass
class Bore:
    name: str
    x: float
    y: float
    d: float


@dataclass
class Result:
    name: str
    mass_g: float
    area_mm2: float
    bore_disp_um: dict = field(default_factory=dict)
    mesh_sep_um: dict = field(default_factory=dict)
    vm_max_mpa: float = 0.0
    vm_p99_mpa: float = 0.0
    compliance: float = 0.0
    n_nodes: int = 0


def _ring_of(poly: Polygon, x: float, y: float, d: float, tol: float = 0.6):
    """Index of the interior ring that is the circle at (x, y, d), or None."""
    for i, ring in enumerate(poly.interiors):
        c = Polygon(ring).centroid
        r = math.sqrt(Polygon(ring).area / math.pi)
        if math.hypot(c.x - x, c.y - y) < tol and abs(2 * r - d) < 2 * tol:
            return i
    return None


def mesh_plate(poly: Polygon, size_mm: float = 1.5, max_area: float | None = None):
    """Triangle mesh of the polygon; every interior ring gets marker 2 + its index."""
    verts, segs, markers, holes = [], [], [], []

    def add_ring(coords, marker):
        coords = list(coords)[:-1]
        start = len(verts)
        verts.extend(coords)
        n = len(coords)
        for k in range(n):
            segs.append((start + k, start + (k + 1) % n))
            markers.append(marker)

    g = segmentize(poly, size_mm)
    add_ring(g.exterior.coords, 1)
    for i, ring in enumerate(g.interiors):
        add_ring(ring.coords, 2 + i)
        holes.append(Polygon(ring).representative_point().coords[0])
    data = {"vertices": np.array(verts), "segments": np.array(segs),
            "segment_markers": np.array(markers, dtype=np.int32).reshape(-1, 1)}
    if holes:
        data["holes"] = np.array(holes)
    area = max_area if max_area is not None else 0.5 * size_mm ** 2
    out = tr.triangulate(data, f"pq28a{area}")
    # boundary node markers per ring from the output segments
    node_marker = {}
    for (a, b), m in zip(out["segments"], out["segment_markers"].ravel()):
        node_marker.setdefault(int(a), set()).add(int(m))
        node_marker.setdefault(int(b), set()).add(int(m))
    mesh = MeshTri(out["vertices"].T.copy(), out["triangles"].T.copy())
    return mesh, node_marker


def solve_plate(name: str, poly: Polygon, bores: dict[str, Bore], fixed_holes: list[tuple[float, float, float]],
                cases: dict[str, dict[str, tuple[float, float]]], meshes: list[tuple[str, str]],
                thickness_mm: float = 6.35, size_mm: float = 1.5) -> dict[str, Result]:
    """cases: {case: {bore_name: (Fx, Fy) in N}}; meshes: pairs of bores whose centre distance matters."""
    mesh, node_marker = mesh_plate(poly, size_mm)
    pts = mesh.p.T
    ring_nodes = {}
    for nd, ms in node_marker.items():
        for m in ms:
            ring_nodes.setdefault(m, []).append(nd)

    def nodes_of(x, y, d):
        i = _ring_of(poly, x, y, d)
        if i is None:
            raise ValueError(f"{name}: no hole of {d} mm at ({x:.1f}, {y:.1f})")
        return np.array(sorted(ring_nodes[2 + i]))

    bore_nodes = {k: nodes_of(b.x, b.y, b.d) for k, b in bores.items()}
    fixed = np.concatenate([nodes_of(*h) for h in fixed_holes])

    e = ElementVector(ElementTriP1())
    basis = Basis(mesh, e)
    lam3, mu = E_MPA * NU / ((1 + NU) * (1 - 2 * NU)), E_MPA / (2 * (1 + NU))
    lam_ps = 2 * lam3 * mu / (lam3 + 2 * mu)  # plane stress
    K = asm(linear_elasticity(lam_ps, mu), basis) * thickness_mm
    D = basis.nodal_dofs[:, fixed].ravel()

    area = poly.area
    results = {}
    for case, loads in cases.items():
        f = np.zeros(basis.N)
        for bname, (fx, fy) in loads.items():
            b = bores[bname]
            F = np.array([fx, fy])
            mag = np.linalg.norm(F)
            if mag == 0:
                continue
            fhat = F / mag
            nds = bore_nodes[bname]
            # edges of this ring: consecutive boundary nodes sorted by angle
            ang = np.arctan2(pts[nds, 1] - b.y, pts[nds, 0] - b.x)
            order = nds[np.argsort(ang)]
            w = np.zeros(len(order))
            for k in range(len(order)):
                a_, c_ = order[k], order[(k + 1) % len(order)]
                mid = 0.5 * (pts[a_] + pts[c_])
                rad = (mid - [b.x, b.y]) / np.linalg.norm(mid - [b.x, b.y])
                cosv = max(0.0, float(rad @ fhat))
                ln = np.linalg.norm(pts[a_] - pts[c_])
                w[k] += 0.5 * cosv * ln
                w[(k + 1) % len(order)] += 0.5 * cosv * ln
            w /= w.sum()
            for nd, wk in zip(order, w):
                f[basis.nodal_dofs[0, nd]] += F[0] * wk
                f[basis.nodal_dofs[1, nd]] += F[1] * wk
        u = solve(*condense(K, f, D=D))
        ux, uy = u[basis.nodal_dofs[0]], u[basis.nodal_dofs[1]]
        # element stress (P1: constant strain)
        t = mesh.t
        x, y = mesh.p
        vm = np.zeros(t.shape[1])
        areas = np.zeros(t.shape[1])
        for j in range(t.shape[1]):
            i0, i1, i2 = t[:, j]
            Bm = np.array([[y[i1] - y[i2], y[i2] - y[i0], y[i0] - y[i1]],
                           [x[i2] - x[i1], x[i0] - x[i2], x[i1] - x[i0]]])
            A2 = (x[i1] - x[i0]) * (y[i2] - y[i0]) - (x[i2] - x[i0]) * (y[i1] - y[i0])
            areas[j] = abs(A2) / 2   # signed A2: about half of triangle's output is clockwise
            ue = np.array([ux[[i0, i1, i2]], uy[[i0, i1, i2]]])
            exx = Bm[0] @ ue[0] / A2
            eyy = Bm[1] @ ue[1] / A2
            gxy = (Bm[1] @ ue[0] + Bm[0] @ ue[1]) / A2
            c = E_MPA / (1 - NU ** 2)
            sxx = c * (exx + NU * eyy)
            syy = c * (eyy + NU * exx)
            sxy = E_MPA / (2 * (1 + NU)) * gxy
            vm[j] = math.sqrt(sxx ** 2 - sxx * syy + syy ** 2 + 3 * sxy ** 2)
        # area-weighted 99th percentile, so a few elements at a support do not decide it
        o = np.argsort(vm)
        cum = np.cumsum(areas[o]) / areas.sum()
        p99 = float(vm[o][np.searchsorted(cum, 0.99)])
        r = Result(name=name, mass_g=area * thickness_mm * RHO_G_MM3, area_mm2=area,
                   vm_max_mpa=float(vm.max()), vm_p99_mpa=p99, compliance=float(f @ u), n_nodes=mesh.p.shape[1])
        centre = {}
        for bname, nds in bore_nodes.items():
            centre[bname] = np.array([ux[nds].mean(), uy[nds].mean()])
            r.bore_disp_um[bname] = 1000 * float(np.linalg.norm(centre[bname]))
        for a_, c_ in meshes:
            ba, bc = bores[a_], bores[c_]
            axis = np.array([bc.x - ba.x, bc.y - ba.y])
            axis /= np.linalg.norm(axis)
            r.mesh_sep_um[f"{a_}-{c_}"] = 1000 * float((centre[c_] - centre[a_]) @ axis)
        results[case] = r
    return results
