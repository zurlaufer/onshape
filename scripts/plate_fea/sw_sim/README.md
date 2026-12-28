# sw_sim: out-of-plane hit test on P3 (Phase A, checkpoint 2026-12-28)

Static cases are solved. **Not done: buckling, the 2.5 mm mesh for the "top held"
cases, the final STATUS entry and the PR.**
Brief: `docs/experiments/out-of-plane-hit-test.md` (branch `claude/ai-cad-manager-1798115164`).

## Resume here

Local only, Windows PC (team CAD, never committed): `C:\Users\zurla\sw-scratch\exp2-p3\`.
Solved sets are in its `results\*.npz`; `run_cases.py` skips those. Python needs `pywin32`,
`numpy`, `matplotlib`, and the `makepy` commands in `swcom.py`. Start SOLIDWORKS first and
wait about 2 minutes for its window. About 4.5 min per set at 2.5 mm, 1 min at 4 mm.

    python -u run_cases.py P3_probe.SLDPRT results 2.5 axial_D_held edge_held drive_rev_held
    python -u run_buckling.py P3_probe.SLDPRT results 4     # written, never run
    python report_cases.py results 4 2.5

## Results so far (6061-T6 ASSUMED, yield 275 MPa, 19 bottom bolt holes fixed)

Peak von Mises, MPa. "Top held" also fixes the three holes at y = 161.7, where a tube stub
bolts on; the files do not show what it joins, so reality lies between the two.

| Case | 4 mm | 2.5 mm | SF | top held (4 mm) |
|---|---|---|---|---|
| Drive, 120 A, reverse | 275 | 292 | **0.94** | 262, SF 1.05 |
| Drive, 120 A, forward | 102 | 109 | 2.5 | 93, SF 3.0 |
| 1b: 135 N along the shaft at D | 144 | 157 | 1.8 | 95, SF 2.9 |
| 3: 1177 N on the top edge | 1364 | 1481 | **0.19** | 1067, SF 0.26 |
| 1a: 5400 N along the shaft at D | 5770 | 6266 | **0.04** | 3811, SF 0.07 |
| 4b: drive reverse + 135 N | 282 | 303 | 0.91 | 263, SF 1.04 |
| 2: 1000 N radial at D, worst of x and y | 64 | - | 4.3 | - |

- **Force at first yield:** along the shaft at D 237 N (top free, 2.5 mm), 390 N (held, 4 mm);
  on the top edge 219 N and 303 N. At C, near the bolts, the plate is far stronger (SF 1.35 at 5400 N, 4 mm).
- 135 N at D moves that bore 5.4 mm and tilts it 2.6 deg (free), 0.26 mm and 0.4 deg (held).
- Drive peak: the web between bores A and B. Halving the current halves it.
- Mesh change 4 to 2.5 mm: 6% on drive reverse, 9% on the out-of-plane cases, not converged to 5%.
- Cases 1a and 3 are linear results far past yield: read them as "fails", not as stresses.
- **Check against the 2D judge, same loads:** 98 MPa, SF 2.8; the judge says 2.7. Its method
  holds, its loads do not (next sections).
- `p3_stress_4mm.png`: the stress picture. `results/report.md` has the full table, bore tilts too.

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

At 120 A this puts 3140 N on B in reverse and 1873 N forward (`p3_loads.py`); `p3_cases.py` has
at most 1890 N. The chain pull at 120 A is 3425 N, a great deal for #25 chain, so 120 A may
never reach the plate: check the team's current limit.

## ASSUMED values

The user did not know these and said to guess (2026-12-27). Mark them ASSUMED in any result.

- 120 A motor current; 20 DP, 20 deg gears; chain pull along the line of centres.
- Robot 60 kg with bumpers and battery; side hit at 3 m/s; 50 mm stopping distance:
  90 m/s2, **5400 N** (case 1a, all of it into P3).
- Shaft and parts 1.5 kg at 90 m/s2: **135 N** (case 1b). Run both.
- D is the intake roller shaft. Not confirmed; C is the other candidate.
- Case 2: with 623.7 mm between plates the couple is nearly a plain radial force on
  the bore. No force chosen, so 1000 N was run.
- Case 3: 60 kg x g x 2 = **1177 N** normal to the plate at the free edge farthest from the bolts.
- 6061-T6. Read the yield from the SOLIDWORKS library.

## Simulation API, measured

- `LoadAddIn` failed until the user had looked in Tools > Add-Ins; then it returned 0.
- **Member numbers in `cosworks.tlb` differ from the live ones** (`BearingLoadBeginEdit` is 5
  there, 12 live; 12 members seen). Fixed-number early binding calls the wrong method.
  `as_cw` looks each one up by name.
- `AddBearingLoad` takes an **array** of faces; its coordinate system must sit exactly on the bore
  axis (rounding to 0.001 mm is refused, error 6) and it acts along one axis only.
- 6061-T6 from the library has a plasticity curve. A static study then waits on a modal message
  box, which looks like a hang. Set `ModelType` to linear elastic.
- **At large deflection SOLIDWORKS switched to a non-linear solution by itself** (1051 instead of
  1068 MPa for 1000 N at D). Out-of-plane sets are solved at 10 N and scaled.
- COM calls cost about 0.1 s each; the PC sleeps after 3 idle minutes (`app()` prevents it).
- `AddForce2` selection type 0 is faces; 2 is beams. Entity arrays go in as plain lists.
- Directions verified: 1000 N at 30 deg plus 100 N axial gave reactions (-866.03, -500.00, -100.00).
- SOLIDWORKS crashes logged: 14:03 and 14:06 on 2026-12-27, before the by-name fix, and 09:46 on
  2026-12-28 as the PC woke from sleep. No user document was open.
