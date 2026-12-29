# sw_sim: out-of-plane hit test on P3 (Phase A, done 2026-12-28)

Brief: `docs/experiments/out-of-plane-hit-test.md`. **Every load, and the 6061-T6 material, is
ASSUMED** (list below). Yield is 275 MPa, from SOLIDWORKS' own library. The 19 bottom bolt-hole
faces are fixed: simpler than bolt connectors, and slightly stiffer than real bolts.

## Results

An out-of-plane hit governs. P3 starts to yield at **237 N along the shaft at bore D** with the top
free, or **354 N** with it held. "Top held" also fixes the three holes at y = 161.7, where a tube
stub bolts on; the files do not show what it joins, so reality lies between the two.

Peak von Mises in MPa and safety factor (SF) at the 2.5 mm mesh:

| Case | Top free | SF | Top held | SF |
|---|---|---|---|---|
| **1a: 5400 N along the shaft at D** | 6266 | **0.04** | 4200 | **0.07** |
| 3: 1177 N on the top edge | 1481 | 0.19 | 1174 | 0.23 |
| Drive, 120 A, reverse (in-plane) | 292 | 0.94 | 277 | 0.99 |
| 4b: drive reverse + 135 N at D | 303 | 0.91 | 278 | 0.99 |
| 4b with the 2D judge's loads | 219 | 1.26 | not run | |
| 1b: 135 N along the shaft at D | 157 | 1.76 | 105 | 2.62 |
| Drive, 120 A, forward (in-plane) | 109 | 2.53 | 104 | 2.66 |
| 2: 1000 N radial at D, worst of x and y | 65 | 4.25 | not run | |

- 4a (drive + 5400 N) equals 1a to within 2%. Push and pull differ by at most 6%.
- Cases 1a and 3 are linear results far past yield: read them as "fails", not as stresses.
- On the top edge the plate yields at 219 N (free) or 276 N (held).
- At bore C, among the bolts, 5400 N gives SF 1.20. Whether the intake shaft is D or C decides a lot.
- **Where:** the drive peak is in the web between bores A and B. The hit peak is at the small boss at
  (-42, 15), top free, or where D's arm meets the held holes, (30, 169). Away from bolts and loads
  (`report_cases.py` "away"), drive reverse is 273 MPa (SF 1.01) and the held hit cases drop 3 to 7%.
- **Bore D under 135 N:** moves 5.4 mm and tilts 2.6 deg (free), 0.26 mm and 0.4 deg (held). Bore B
  moves 0.35 mm and tilts 0.85 deg (free). In-plane drive moves no bore more than 0.1 mm.
- **Buckling is not the limit.** Lowest load factor 59 under 4b and 4.0 under 4a (top free), 59 and
  10 (held). `run_buckling.py`; the 2.5 mm mesh changes the two rechecked cases by 1 to 2%.
- **Mesh, 4 to 2.5 mm:** peaks rise by up to 12% (1a: 9% free, 10% held), so they are still climbing at fillets; the drive value
  away from the edges moves under 1%. 42,037 and 110,036 nodes, quadratic tetrahedra.
  Case 2 has the fine mesh only for x at D, its worst; y at D and both at C are 4 mm only.
- **Check on the 2D judge, same loads:** SF 2.67 here against its 2.7. Its method holds; its loads
  do not (below). `topopt.py` trained on the same loads.
- Mass 289.3 g. Run time: about 1 min per study at 4 mm, 4 min at 2.5 mm.
- Manual fixes: one click on a material message box, before the script set the linear model.

`p3_stress.png` is the picture.

## Rerun

Windows PC only (team CAD, never committed): `C:\Users\zurla\sw-scratch\exp2-p3\`. Solved sets are
in `results\*.npz` and `run_cases.py` skips them. Python needs `pywin32`, `numpy`, `matplotlib`, and
the `makepy` commands in `swcom.py`. Start SOLIDWORKS first; its window takes about 2 minutes.
Keep the laptop lid open: closing it suspends the run.

    python -u run_cases.py P3_probe.SLDPRT results 2.5
    python -u run_buckling.py P3_probe.SLDPRT results 4
    python report_cases.py results 4 2.5
    python plot_cases.py results 2.5 p3_stress.png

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
- COM calls cost about 0.1 s each; the PC sleeps after 3 idle minutes (`app()` prevents that, but
  not a closed lid).
- Buckling returns negative factors for loads that would have to be reversed; set
  `ExtractPositiveBucklingFactorsOnly`.
- `AddForce2` selection type 0 is faces; 2 is beams. Entity arrays go in as plain lists.
- Directions verified: 1000 N at 30 deg plus 100 N axial gave reactions (-866.03, -500.00, -100.00).
- SOLIDWORKS crashes logged: 14:03 and 14:06 on 2026-12-27, before the by-name fix, and 09:46 on
  2026-12-28 as the PC woke from sleep. No user document was open.
