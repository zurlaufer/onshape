import sys, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shapely.geometry import box, Point
from plate_fea import solve_plate, Bore, E_MPA, NU
L, H, t, P = 400.0, 30.0, 6.35, 100.0
# clamp: a 40 mm block with 6 bolt holes; beam from x=0 to x=L; load hole at x=L
plate = box(-40, -H/2, L + 15, H/2)
holes = [(-30, -9, 5), (-30, 0, 5), (-30, 9, 5), (-10, -9, 5), (-10, 0, 5), (-10, 9, 5)]
plate = plate.difference(Point(L, 0).buffer(4, 64))
for h in holes:
    plate = plate.difference(Point(h[0], h[1]).buffer(h[2]/2, 64))
for size in (2.0, 1.2, 0.8):
    r = solve_plate("strip", plate, {"tip": Bore("tip", L, 0, 8)}, holes,
                    {"down": {"tip": (0.0, -P)}}, [], thickness_mm=t, size_mm=size)["down"]
    I = t * H**3 / 12; G = E_MPA / (2*(1+NU))
    Leff = L - (-10)  # from the last bolt row
    d_eb = P * Leff**3 / (3 * E_MPA * I) + P * Leff / (5/6 * G * t * H)
    print(f"size {size}: nodes {r.n_nodes}, tip {r.bore_disp_um['tip']:.1f} um, beam theory {1000*d_eb:.1f} um "
          f"(ratio {r.bore_disp_um['tip']/(1000*d_eb):.3f}); root stress theory {P*Leff*(H/2)/I:.1f} MPa, fea p99 {r.vm_p99_mpa:.1f} max {r.vm_max_mpa:.1f}")
