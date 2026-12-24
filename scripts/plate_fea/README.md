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
- `p3_cases.py`: load cases for the 2026 intake gearbox plate P3 from the team's
  parts (Kraken X60 via `src/physics/motors.py`, 20 DP gears). Assumptions are
  marked ASSUMED in the code.
- `variants.py`: the same layout with thinner ribs, clipped by the
  `standards.toml` keep-outs and opened to the end mill.

What it cannot see: out-of-plane bending, impacts and buckling. Those need
SOLIDWORKS Simulation or a plate-bending model. The team's DXFs are not
committed; they come from the team Drive.
