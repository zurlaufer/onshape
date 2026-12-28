"""Case 5: linear buckling of P3 under case 4 (drive at 120 A plus the axial force at D).

    python run_buckling.py P3_COPY.SLDPRT OUT_DIR MESH_MM

A load factor multiplies the WHOLE load set: 5 means buckling at five times these
loads. Also run without the axial force, which bends the plate rather than
compressing it.
"""
import sys
import time

import p3_loads as L
from run_cases import HELD
from simlib import C, Plate, Study, as_cw, fresh_open
from swcom import app


def main(path, out, mesh_mm):
    sw = app()
    try:
        doc = fresh_open(sw, path); plate = Plate(doc)
        bolts = [f for f, d, x, y in plate.cylinders() if abs(d - 5.0) < 0.05 and y < -3]
        top = [f for x, y in HELD for f in plate.hole_faces(5.0, x, y)]
        with open(f"{out}/buckling_{mesh_mm:g}mm.txt", "a") as log:
            for sense, label in ((1, "fwd"), (-1, "rev")):
                for axial, held in ((0.0, False), (L.AXIAL_INERTIA_N, False), (L.AXIAL_INERTIA_N, True)):
                    t = time.time()
                    name = f"buck_{label}_{axial:.0f}{'_held' if held else ''}"
                    st = Study(sw, doc, plate, name, bolts + (top if held else []), C.swsAnalysisStudyTypeBuckling)
                    for bore, f in L.drive(sense).items():
                        st.bearing(*L.BORES[bore], *f)
                    if axial:
                        st.force_z(plate.hole_faces(*L.BORES["D"]), axial)
                    as_cw(st.st.BucklingStudyOptions, "ICWBucklingStudyOptions").BucklingModes = 3
                    st.mesh(mesh_mm)
                    r = st.run().GetBucklingLoadFactors()
                    line = f"{name} {r} {time.time()-t:.0f}s"
                    print(line, flush=True); log.write(line + "\n"); log.flush()
    finally:
        sw.CommandInProgress = False


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]))
