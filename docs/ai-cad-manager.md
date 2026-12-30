# AI-CAD project: brief for the managing session

Read this first, then `CLAUDE.md`, the top of `STATUS.md` and the two newest
`FINDINGS.md` entries. This file is the manager's memory. Update it when the plan
changes; do not let it grow into a log (the log is `STATUS.md`).

## The goal

**A dependable way for the team (FRC 7845) to CAD with AI, soon.** "Dependable"
means:
- the part is right: dimensions, fits, strength and manufacturability are checked by numbers, not by eye;
- it is native, editable CAD the team can keep working on;
- it costs little: tokens, API allocation and student time.

The team CADs in **SolidWorks** through the 2027 season. Onshape is a 2028
decision (`STATUS.md`, planning context).

## What is established (with where it is recorded)

- **Onshape copilot (this repo).** It works. But the main account's annual API
  allocation is spent: every call returns 402 since 2026-12-03. A second account
  exists for live runs (`STATUS.md`, Blockers).
- **SolidWorks via `solidworks-mcp`.** A team session drew real parts with
  `solidworks-mcp` 0.22.x (MIT, a single developer, who has announced he is
  stopping development) (FINDINGS 2026-12-21).
  - Drawing works and spends no API allocation.
  - The one part judged against a human baseline, a lightened plate, came out
    worse than the team's own.
  - SolidWorks crashed once, with the user's files open.
- **The physics is CAD-agnostic and offline:** `src/physics/` (motors,
  geartrain, climber), `standards.toml`, and `frc_check_design`.
- **Independent plate judge:** `scripts/plate_fea/`, a 2D plane-stress solver
  validated within 0.6% of beam theory (STATUS 2026-12-24).
  - The team's P3 (2026 intake gearbox) is 289 g at 1/4 in, with a safety factor
    of **0.96** at 120 A in reverse. The 2.7 reported before used loads that did
    not match the assembly (corrected 2026-12-30, `scripts/plate_fea/README.md`).
  - The limit in plane is the thin web between bores A and B.
- **Computed load-path layout (SIMP):** `scripts/plate_fea/topopt.py`. Finished
  (STATUS 2026-12-24), in-plane only. At the same 289 g it has a safety factor of
  16.9 against the team's 2.7 on the trained cases, and 9.5 against 2.0 on the
  held-out chain case. But on a held-out 300 N push on D it is weaker (7.9 against
  12.0) and 5x less stiff (164 um against 30 um). The first run was invalid: about
  half of `triangle`'s elements are clockwise and the optimiser used the signed
  area. Checked by the manager: picture, the abs-area fix, 535 tests.
  - Verdict: not worth a SolidWorks part as it is (big pockets, standoff bosses on
    long single ribs, nothing out of plane). Lesson kept: the team's weak spot is
    the 120 A chain load near A/B; a solid band from the gear bores to D carries
    it at about 5x lower stress.
  - **Corrected 2026-12-30:** the numbers above used the wrong loads. On the
    assembly's loads the team is at 0.96, that layout 3.65, and a new one 3.78.
    No drive load reaches D, so the useful part is the solid area around A and B,
    not a band up to D.

## How to judge any AI-made part

Against the team's own part for the same job, under the same loads, with the
same judge. Record:
- mass;
- safety factor and stress, with the load cases named;
- displacement at bearings and gear-mesh separation;
- whether it obeys `standards.toml`;
- whether the sketches are fully defined and editable;
- manual fixes needed, time, tokens and crashes.

**Judge on cases the design never saw** as well as the ones it was made for.

## Open experiments, in order

1. **Computed layout vs the team's P3.** Done 2026-12-24 (above): not as it is.
2. **Out-of-plane hit test in SOLIDWORKS Simulation.** Phase A done 2026-12-30
   (PR #11, `scripts/plate_fea/sw_sim/README.md`; loads corrected in PR #12).
   Checked by the manager: the two PRs merge together, 535 tests pass, and
   `sw_sim/p3_loads.py` reproduces B = 3,140 N. Every load is ASSUMED.
   - Drive at 120 A, reverse: safety factor 0.94 (SolidWorks) and 0.96 (2D judge)
     on the same loads, peaking in the A-B web. The 2.7 reported earlier was wrong.
   - Side hit along the shaft at D: P3 yields at 237 N with the top free, 354 N
     with it held. The 5,400 N case (SF 0.04) is a harsh guess. Buckling is not a
     concern.
   - **Blocked on four team answers:** the intake current limit; what the top tube
     bolts to; whether the roller shaft is in D or C; and whether P3 or its A-B web
     ever bent or cracked on the robot. The last one calibrates everything: the
     plate survived a season. Rerun only what changes.
   - Phase B (P3 with solid material around A and B, and the computed layout)
     waits for those answers. CAD copies and solved studies exist only on the
     user's PC in `C:\Users\zurla\sw-scratch\exp2-p3`.
   - Lessons: the wrong number came from loads guessed without the assembly, not
     from the solver. Start every strength check from the real assembly. Driving
     Simulation over COM works but cost more than 30 h of wall time: two
     cosworks.dll crashes (dispatch ids differ from the type library, so call by
     name) and PC sleep. Worth a FINDINGS entry via `session-review` on the PC.
3. **Beyond plates.** A gearbox from motor and ratio, checked against
   `geartrain.py` and `motors.py`. Then editing an existing team part (change one
   feature, check the rebuild), and an assembly with COTS STEP files plus
   interference and motion checks. Then a cuttable manufacturing drawing or DXF,
   and sheet metal, which `solidworks-mcp` lacks.
4. **Bring the physics to SolidWorks sessions.** Expose `src/physics` and the
   standards so a SolidWorks session uses them instead of re-inventing them.

## Delegation: keep this session's context for decisions

- **Hand off anything long:** a research pass, a multi-hour build, a big
  transcript read, an optimisation run. Use `create_session` with a
  self-contained brief: goal, inputs, what was ruled out, where to write the
  result, what not to touch.
  - Collect only the conclusion.
  - Check the result yourself before reporting it: run its check, look at its
    picture.
- **SolidWorks work cannot run in a cloud session.** It drives SolidWorks over
  COM on the Windows PC where it is installed. Either ask the user to open
  Claude Code on that PC with this brief, or have them share a folder through
  Remote Control. Rules there:
  - work only on copies;
  - never save to the team Drive (`G:`);
  - save and close the user's own work first;
  - one SolidWorks driver at a time;
  - pin `solidworks-mcp` to 0.22.2.
- **Results land in the repo:** `STATUS.md` session log, `FINDINGS.md` for real
  usage sessions, code under `scripts/`. A cloud container is wiped when it
  idles, so commit and push.

## Rules that do not bend

- **No live Onshape calls** without the user asking. Every success spends the
  year's allocation.
- **The team Drive is read-only.** Download only what an experiment needs; team
  CAD files are not committed to the repo.
- **Team rules beat generic FRC ones.** Never invent a `standards.toml` number;
  say when a default applies.
- **Language:** the user writes Hebrew, so reply in Hebrew. Code, docs and
  commits stay in English.
- **No merging without the user's own ask.**
