# sw_sim: out-of-plane hit test on P3 (Phase A, NOT FINISHED)

State on 2026-12-27. **No load case has been solved. There are no stress,
displacement or buckling results yet.** What exists is the geometry, the real
support and drive layout, and most of the Simulation API know-how.
Brief: `docs/experiments/out-of-plane-hit-test.md` (branch `claude/ai-cad-manager-1798115164`).

## Resume here

1. Local files, on the Windows PC only (team CAD, never committed), in
   `C:\Users\zurla\sw-scratch\exp2-p3\`: the downloaded gearbox part and assembly,
   `gearbox_work.SLDPRT`, `P3_study.SLDPRT` (P3 alone), `P3_probe.SLDPRT`.
2. Python: a venv with `pywin32` (the first one was in a temp folder and may be
   gone), then the three `makepy` commands in `swcom.py`.
3. Run `probe_api.py` on a copy of `P3_study.SLDPRT`. **Its last run was stopped
   after a few minutes so the PC could be shut down. Its output was piped through
   `tail`, so how far it got is unknown: it may have been working.** Run it without
   a pipe, output to a file. Start from a
   freshly started SOLIDWORKS with no documents open.
   The reactions must sum to (-866.03, -500.00, -100.00) N.
4. Only then write the case runner. Superpose nodal stresses only between loads
   whose direction is fixed: a sinusoidal bearing load is not linear in its angle.

## P3, measured from the part

- Body `Cut-Extrude19`: 6.35 mm, 107,166 mm3, 289.3 g at 2.70 g/cm3; z 308.65 to 315.00.
  Bores match `p3_cases.py` with x negated. 19 bolt holes (5 mm, y < -3).
- The part came from the `Intake_2026 Robot` folder, not `... V2` as the brief says.
  The V2 file has a different size and was not compared.
- No material is assigned in the part.

## The 2D judge's loads do not describe P3 (from the assembly)

| `p3_cases.py` | Assembly |
|---|---|
| 10T:50T first stage | **8T:50T** at 38.10 mm centres, so 18.75:1 overall, not 15:1 |
| chain B to D | 12T on B (z 329.6) to **36T at (-295.7, 102.6)**, outside P3 |
| each plate carries half | see the shares below |
| motor load on bore M | motor sits on the inner plate; no bearing at M in P3 |

Share of each load that P3 carries (lever rule between plate mid-planes, loads at
component origins; the gears' face widths fit the gaps if origins are mid-face):

- A, between the inner plate (z 277.0) and P3 (311.8): 0.32 of the 50T force, 0.68 of the 18T force.
- B, between P3 and the outer plate (343.2): **1.35** of the 54T force (it overhangs
  inboard), 0.43 of the chain pull.
- C and D run to the far side plate, 623.7 mm away, and carry no drive load here.

By hand at 120 A (2.241 N m): 54T force about 1304 N, chain about 3425 N, so about
1770 N and 1480 N on B before vector addition. `p3_cases.py` has at most 1890 N on B.
**Its safety factor of 2.7 should be recomputed with these loads.**

## ASSUMED values

The user did not know these and said to guess (2026-12-27). Mark them ASSUMED in any result.

- 120 A motor current; 20 DP, 20 deg gears; chain pull along the line of centres.
- Robot 60 kg with bumpers and battery; side hit at 3 m/s; 50 mm stopping distance:
  90 m/s2, **5400 N** (case 1a, all of it into P3).
- Shaft and parts 1.5 kg at 90 m/s2: **135 N** (case 1b). Run both.
- D is the intake roller shaft. Not confirmed; C is the other candidate.
- Case 2: with 623.7 mm between plates the couple is nearly a plain radial force on
  the bore. No force chosen; run 1000 N and report the force at yield.
- Case 3: 60 kg x g x 2 = **1177 N** normal to the plate at the free edge farthest from the bolts.
- 6061-T6. Read the yield from the SOLIDWORKS library.

## Simulation API, measured

- `LoadAddIn` failed until the user had looked in Tools > Add-Ins; then it returned 0.
- `AddBearingLoad` takes an **array** of faces. The run that passed a single face
  ended with SOLIDWORKS crashing. Its coordinate system's Z must lie on the bore
  axis (API help), and it acts along one axis only, hence `csys_at`.
- `AddForce2` selection type 0 is faces; 2 is beams.
- A `VT_ARRAY|VT_DISPATCH` VARIANT failed with "Memory is locked"; a list works.
- The material needs the full path of `solidworks materials.sldmat`.
- Two SOLIDWORKS crashes on 2026-12-27: 14:03 (`cosworks.dll`, c0000005) and
  14:06 (heap corruption, c0000374). No user document was open.
- Untested: `Study.bearing`, `csys_at`, `force_z`, `mesh`, `run`.
