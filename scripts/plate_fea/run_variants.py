import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from plate_fea import plate_from_dxf, solve_plate, YIELD_MPA
from p3_cases import BORES, MESHES, cases, fixed_holes
from variants import grow, solid_plate
poly, circles = plate_from_dxf(sys.argv[1])
fx = fixed_holes(circles)
cs = {}
for amps in (40.0, 120.0):
    _, c = cases(amps, chain_to="D"); cs.update(c)
designs = {"solid (no pockets)": solid_plate(poly), "team original (ribs 5 mm)": poly}
for k in (0.5, 1.0):
    designs[f"ribs {5-2*k:.0f} mm"] = grow(poly, k)
fig, axes = plt.subplots(1, len(designs), figsize=(4 * len(designs), 4.4))
rows = []
for ax, (name, g) in zip(axes, designs.items()):
    res = solve_plate(name, g, BORES, fx, cs, MESHES, size_mm=1.5)
    worst = max(res.values(), key=lambda r: r.vm_p99_mpa)
    wcase = max(res, key=lambda k: res[k].vm_p99_mpa)
    dmax = max(max(r.bore_disp_um.values()) for r in res.values())
    sep = max(max(abs(v) for v in r.mesh_sep_um.values()) for r in res.values())
    rows.append((name, worst.mass_g, worst.vm_p99_mpa, worst.vm_max_mpa, YIELD_MPA / worst.vm_max_mpa, dmax, sep, wcase))
    xs, ys = g.exterior.xy; ax.fill(xs, ys, color="#9ab", ec="k", lw=.4)
    for r_ in g.interiors:
        xs, ys = r_.xy; ax.fill(xs, ys, color="white", ec="k", lw=.4)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_title(f"{name}\n{worst.mass_g:.0f} g, SF {YIELD_MPA/worst.vm_max_mpa:.1f}", fontsize=9)
fig.savefig(sys.argv[2], dpi=120, bbox_inches="tight")
print(f"{'design':20s} {'mass g':>7s} {'vM p99':>7s} {'vM max':>7s} {'SF':>5s} {'bore um':>8s} {'mesh um':>8s}  worst case")
for r in rows:
    print(f"{r[0]:20s} {r[1]:7.1f} {r[2]:7.1f} {r[3]:7.1f} {r[4]:5.1f} {r[5]:8.1f} {r[6]:8.1f}  {r[7]}")
