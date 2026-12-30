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

# Factor None: scale the 1000 N set to first yield. The assumed 5400 N hit is the same
# picture many times past yield, where a linear stress means nothing.
PANELS = [("drive_rev", 1.0, "Drive, 120 A reverse"),
          ("axial_D", None, "Side hit at first yield, top free:\n{:.0f} N along the shaft at D"),
          ("axial_D_held", None, "Side hit at first yield, top held:\n{:.0f} N along the shaft at D")]


def main(d, mesh, out):
    data = load(d, mesh)
    panels = [p for p in PANELS if p[0] in data]
    fig, axes = plt.subplots(1, len(panels), figsize=(5.2 * len(panels), 6.2), layout="constrained", squeeze=False)
    for ax, (name, k, title) in zip(axes[0], panels):
        xyz, vm = data[name]["xyz"], von_mises(data[name]["s"])
        k = k or YIELD / vm.max()
        vm = vm * k
        order = np.argsort(vm)                     # draw the highest last, on top
        sc = ax.scatter(xyz[order, 0], xyz[order, 1], c=vm[order], s=1.6, cmap="viridis", vmin=0, vmax=YIELD, linewidths=0)
        i = vm.argmax()
        ax.annotate(f"{vm[i]:.0f} MPa (SF {YIELD/vm[i]:.1f})", xyz[i, :2], (-140, 150), fontsize=10,
                    arrowprops=dict(arrowstyle="->", color="black"))
        for b, (dd, x, y) in L.BORES.items():
            ax.text(x, y, b, ha="center", va="center", fontsize=10, fontweight="bold")
        ax.set_title(title.format(1000 * k), fontsize=11); ax.set_aspect("equal"); ax.set_xlabel("x, mm")
    axes[0][0].set_ylabel("y, mm")
    fig.colorbar(sc, ax=axes[0], label=f"von Mises, MPa (scale ends at yield, {YIELD:.0f})", shrink=0.8)
    fig.suptitle(f"P3, SOLIDWORKS Simulation, {mesh} mm mesh, 19 bottom bolt holes fixed. Loads ASSUMED.", fontsize=12)
    fig.savefig(out, dpi=110)


if __name__ == "__main__":
    main(*sys.argv[1:4])
