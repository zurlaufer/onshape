"""Check load directions and units of the Simulation API on P3 before the real cases.

One static study: the 19 bottom bolt holes fixed, a 1000 N bearing load at 30 deg
on bore B, 100 N along +Z on the same bore. The reactions must sum to
(-866.03, -500.00, -100.00) N; anything else means a direction or unit is wrong.

    python scripts/plate_fea/sw_sim/probe_api.py P3_COPY.SLDPRT
"""
import math
import sys
import time

from simlib import C, Plate, Study, as_cw, fresh_open
from swcom import app, mismatches

B = (28.575, -106.4, 38.086)


def main(path):
    sw = app()
    t = time.time()
    doc = fresh_open(sw, path)
    plate = Plate(doc)
    print(f"opened, {len(plate.cylinders())} Z cylinders, {time.time()-t:.1f}s", flush=True)
    bolts = [f for f, d, x, y in plate.cylinders() if abs(d - 5.0) < 0.05 and y < -3]
    st = Study(sw, doc, plate, "probe", bolts)
    print("study ready,", len(bolts), "holes fixed", flush=True)
    st.bearing(*B, 1000 * math.cos(math.radians(30)), 1000 * math.sin(math.radians(30)))
    print("bearing ok", flush=True)
    st.force_z(plate.hole_faces(*B), 100.0)
    print("axial ok", flush=True)
    t = time.time(); print("nodes, elements:", st.mesh(4.0), f"{time.time()-t:.1f}s", flush=True)
    t = time.time(); res = st.run(); print(f"solved {time.time()-t:.1f}s", flush=True)
    rf, err = res.GetReactionForcesAndMoments(1, None, 0)
    print("reaction err", err, "len", len(rf), "head", [round(v, 3) for v in rf[:18]])
    print("sum:", [round(sum(rf[i::9]), 2) for i in (1, 2, 3)])
    s, err = res.GetStress(0, 1, None, C.swsStrengthUnitNewtonPerSquareMillimeter)
    print("stress err", err, "len", len(s), "head", [round(v, 3) for v in s[:24]])
    n = as_cw(st.st.Mesh, "ICWMesh").GetNodes()
    print("nodes len", len(n), "head", [round(v, 5) for v in n[:8]])
    print("minmax:", res.GetMinMaxStress(C.swsStressComponentVON, 0, 1, None, 3))


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    finally:
        print("dispid mismatches:", sorted(mismatches))
        app().CommandInProgress = False
