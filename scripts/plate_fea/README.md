# plate_fea: an independent 2D judge for gearbox side plates

Spike, 2026-12-24 (cloud session). Offline, **0 Onshape requests**, no SolidWorks.
Linear plane stress (scikit-fem, P1 triangles from `triangle`) on a plate read
from a DXF. Loads are bearing pressures on the bores, supports are bolt-hole
rings. Every design gets the same loads, so the ranking does not depend on the
thickness or the absolute load, only on the layout.

Not in `requirements.txt`. In a scratch venv:

    pip install ezdxf shapely matplotlib scikit-fem triangle scipy
    python -I scripts/plate_fea/validate_fea.py              # cantilever vs beam theory
    python -I scripts/plate_fea/run_variants.py P3.dxf out.png

- `plate_fea.py`: DXF to polygon, mesh, solve, report mass, bore and gear-mesh
  displacement, von Mises (max and area-weighted 99th percentile).
- `p3_cases.py`: load cases for the 2026 intake gearbox plate P3, from the team's
  assembly (Kraken X60 via `src/physics/motors.py`, 8T:50T, 18T:54T, #25 chain).
  Assumptions are marked ASSUMED in the code. Corrected 2026-12-30; see below.
- `topopt.py`: SIMP load-path layout at the team's solid area (trained on
  120 A drive plus a 300 N push on D), turned into a cuttable one-piece plate with every
  original hole kept, then judged with `plate_fea` against the original on
  trained and held-out cases. Writes `<prefix>_rho.npz`, `_compare.png` and
  `_computed.dxf`:

      python -I scripts/plate_fea/topopt.py P3.dxf out/p3              # optimise (~3-5 min) + judge
      python -I scripts/plate_fea/topopt.py P3.dxf out/p3 --from-npz   # rebuild + judge only (~1 min)

  Keep-outs come from `standards.toml` (border, min rib, end mill). The bore web
  (5 mm) and the bolt boss (2.5 mm) are measured on the team's P3. Result on P3:
  `p3_topopt_compare.png` and the table below.
- `variants.py`: the same layout with thinner ribs, clipped by the
  `standards.toml` keep-outs and opened to the end mill.

## Results on P3, corrected 2026-12-30

Until 2026-12-30 the cases assumed 10T:50T, a chain from B to D and half of every load on
each plate. The assembly shows 8T:50T, a chain that leaves the plate for a separate shaft, and
P3 carrying 1.35 times the 54T gear force. The worst load on B is 3140 N, not 1890 N.

Lowest safety factor on yield (276 MPa), 1/4 in plate:

| Design | Mass | Old loads | Corrected, 120 A | 300 N on D or C, held out |
|---|---|---|---|---|
| Team P3, 5 mm ribs | 289 g | 2.8 | **0.96** | 13.3 |
| Same, 4 mm ribs | 263 g | 2.2 | 0.76 | |
| Same, 3 mm ribs | 236 g | 1.6 | 0.70 | |
| Computed layout, old loads | 289 g | 16.9 | 3.65 | 8.4 |
| **Computed layout, corrected loads** | 289 g | | **3.78** | 10.2 |

- SOLIDWORKS Simulation gives 0.94 for the team's P3 on the same loads (292 MPa against 289).
- The peak is in the thin web between bores A and B. Both computed layouts leave that area solid.
- 120 A is ASSUMED, and stress scales with current. At 60 A the team's P3 would be at 1.9.
- These are in-plane results only. The computed layout is sparse near D, and nothing here says how it takes a
  hit along the shaft, which is what governs P3.

What it cannot see: out-of-plane bending, impacts and buckling. Those need
SOLIDWORKS Simulation or a plate-bending model. The team's DXFs are not
committed; they come from the team Drive.
