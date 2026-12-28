"""PNG of von Mises on P3 for the deciding load sets, from the saved nodes.

    python plot_cases.py RESULTS_DIR MESH OUT.png
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import p3_loads as L
from report_cases import YIELD, load, von_mises

PANELS = [("drive_rev", 1.0, "Drive, 120 A reverse"),
          ("axial_D", L.AXIAL_INERTIA_N / 1000, f"{L.AXIAL_INERTIA_N:.0f} N along the shaft at D, top free"),
          ("axial_D_held", L.AXIAL_INERTIA_N / 1000, f"{L.AXIAL_INERTIA_N:.0f} N along the shaft at D, top held")]


def main(d, mesh, out):
    data = load(d, mesh)
    panels = [p for p in PANELS if p[0] in data]
    fig, axes = plt.subplots(1, len(panels), figsize=(5.2 * len(panels), 6.2), layout="constrained", squeeze=False)
    for ax, (name, k, title) in zip(axes[0], panels):
        xyz, vm = data[name]["xyz"], von_mises(data[name]["s"]) * k
        order = np.argsort(vm)                     # draw the highest last, on top
        sc = ax.scatter(xyz[order, 0], xyz[order, 1], c=vm[order], s=2.2, cmap="viridis", vmin=0, vmax=YIELD, linewidths=0)
        i = vm.argmax()
        ax.annotate(f"{vm[i]:.0f} MPa (SF {YIELD/vm[i]:.1f})", xyz[i, :2], (-140, 150), fontsize=10,
                    arrowprops=dict(arrowstyle="->", color="black"))
        for b, (dd, x, y) in L.BORES.items():
            ax.text(x, y, b, ha="center", va="center", fontsize=10, fontweight="bold")
        ax.set_title(title, fontsize=11); ax.set_aspect("equal"); ax.set_xlabel("x, mm")
    axes[0][0].set_ylabel("y, mm")
    fig.colorbar(sc, ax=axes[0], label=f"von Mises, MPa (scale ends at yield, {YIELD:.0f})", shrink=0.8)
    fig.suptitle(f"P3, SOLIDWORKS Simulation, {mesh} mm mesh, 19 bottom bolt holes fixed. Loads ASSUMED.", fontsize=12)
    fig.savefig(out, dpi=110)


if __name__ == "__main__":
    main(*sys.argv[1:4])
