# Experiment 2: out-of-plane hit test on gearbox plate P3 (SOLIDWORKS Simulation)

Brief for a Claude Code session on the Windows PC with SolidWorks. Self-contained:
read this, then `docs/ai-cad-manager.md` ("How to judge any AI-made part" and the
SolidWorks rules). Code, docs and commits in English; the user writes Hebrew, so
reply in Hebrew. **No Onshape API calls.**

## Why

`scripts/plate_fea/` is a 2D plane-stress judge. It says the team's P3 (2026 intake
gearbox side plate, 289 g at 1/4 in, 62.6% removed) has safety factor 2.7 in its
worst in-plane case (120 A plus #25 chain) and that in-plane stiffness is far from
the limit (STATUS 2026-12-24). It cannot see bending out of the plate's plane,
impacts or buckling, and in FRC those probably govern. This experiment measures
them, so that lightening a plate (by a person, by `solidworks-mcp`, or by the
computed layout in `scripts/plate_fea/topopt.py`) is judged on what actually breaks
plates.

## Safety rules (from the manager brief; they do not bend)

- Save and close the user's own SolidWorks work **before** starting. Ask first.
- Work only on **copies** in a local scratch folder. **Never save to the team
  Drive (`G:`)**, never overwrite a team file.
- One SolidWorks driver at a time. Close only what you opened.
- If you drive SolidWorks through `solidworks-mcp`, pin it to **0.22.2**.
- Do not commit team CAD files (SLDPRT, DXF, STEP) to the repo. Results, numbers,
  small PNGs and scripts only.

## Plates to test

- **Phase A (now):** the team's own P3, copied from the 2026 intake gearbox of
  "Intake_2026 Robot V2". Establish the method and the baseline numbers.
- **Phase B (later, same setup):** the team's truss with a thickened band from
  the gear bores up to D (where the 2D judge puts the 120 A chain load), P3 with 4 mm and 3 mm ribs (263 g and 236 g in
  the 2D judge, from `scripts/plate_fea/variants.py`) and the computed layout from
  `topopt.py` once its PR lands. The manager will supply those as DXFs; extrude them
  at the same thickness and material.

## Setup

- Material: confirm from the part (likely 6061-T6). Use the part's own thickness.
  Report the yield value SolidWorks uses.
- Fixtures: the bottom tube's bolt holes (19 in the DXF), as bolted to the tube.
  Prefer bolt connectors or fixed hole faces; say which and why.
- Bearings: load on the bore faces (bearing load or remote load through the shaft
  axis), not on a single point.
- Mesh: run a convergence check (at least two mesh sizes) and report how much the
  peak stress changed. Read stress away from singular corners; report max and a
  value at the rib, and say where each is.

## Load cases

The derivation must be written down; any number not taken from the team, a vendor
or a rule is marked **ASSUMED** and listed for the user to confirm. Do not invent
a `standards.toml` number.

1. **Out-of-plane shaft load:** a side hit on the intake transmits a force along the
   shaft axis into the bores (push and pull). Size it from robot mass and an
   assumed deceleration over an assumed stopping distance, or from a stated
   bumper-impact force. ASSUMED values marked.
2. **Bending moment at a bore:** a hit on the end of a cantilevered intake shaft,
   reacted by the two side plates as a couple. Use the real shaft spacing between
   the plates from the assembly.
3. **Edge hit:** a force normal to the plate on its free edge (the plate itself
   strikes something, or is struck), at the most exposed point.
4. **Combined:** the 2D judge's worst in-plane case (120 A + chain, loads in
   `scripts/plate_fea/p3_cases.py`) together with case 1.
5. **Buckling** (linear buckling study) under case 4: report the load factor.

## Record (per plate, per case)

- mass (g); peak and rib von Mises (MPa); safety factor on yield;
- displacement at each bore along the shaft axis, and bore tilt (this is what
  misaligns gears and bearings);
- buckling load factor;
- which case governs, and whether it is out-of-plane (the question this answers);
- mesh sizes and the change between them; run time; crashes; manual fixes.

Save a PNG of the stress plot for the governing case.

## Deliverable

- A `STATUS.md` session-log entry at the top of "## Session log" with the numbers
  above and every ASSUMED value.
- Any script you wrote, under `scripts/plate_fea/sw_sim/`.
- Commit on a new branch from `corpus-and-team-standards`, push, and open a
  ready-for-review PR into `corpus-and-team-standards`. Do not merge.
- Report to the user (in Hebrew): does an out-of-plane case govern P3, by how much,
  and what that means for how far the plate can be lightened.
