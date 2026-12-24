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
    of 2.7 in the 120 A plus chain case.
  - In-plane stiffness is not what limits it.
- **Computed load-path layout (SIMP):** `scripts/plate_fea/topopt.py`. It is
  meant to produce a layout at the team's mass, judged on trained and held-out
  cases. **Not finished.** The optimisation itself runs (about 5 min,
  `<prefix>_rho.npz` saved), but `to_plate()` produces a plate the judge
  rejects: `no hole of 5.0 mm at (-60.0, -7.5)`. Likely cause: the contour cuts
  the plate into pieces, and keeping the largest piece drops a bolt hole. Fix
  it by debugging from the saved npz, not by rerunning the optimisation.
  - **Delegated 2026-12-24** to worker session `session_01BiB8GWpARp9Xc5VcJ7YBPv`
    (reports to the manager; branch `claude/topopt-to-plate`, PR into
    `corpus-and-team-standards`). No npz is
    committed, so it reruns the optimisation once, then iterates from the npz.
    Check its numbers and picture before reporting them.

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

1. **Computed layout vs the team's P3.** Finish `topopt.py` (above), get its result, and
   decide whether a computed layout is worth turning into a SolidWorks part.
2. **Out-of-plane hit test in SOLIDWORKS Simulation** on the same plates. The
   2D judge cannot see bending or impacts, and in FRC those probably govern.
   This needs the Windows PC with SolidWorks (see Delegation).
   **Chosen by the user as next (2026-12-24).** Brief:
   `docs/experiments/out-of-plane-hit-test.md`. No folder is shared through
   Remote Control; the user chose to run it in Claude Code on that PC.
   Expect its result as its own PR into `corpus-and-team-standards`; check
   it there before reporting.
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
