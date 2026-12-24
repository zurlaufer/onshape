# Findings from use

What happened when someone actually used this, and what changed as a result.

`STATUS.md` records **what is true now**. This records **what we learned, and
when**. Different in kind, and this one grows faster.

One entry per real session. Run `scripts/analyse_session.py` for the numbers;
write the interpretation by hand, because the numbers do not contain it.

> **The counts say where to look. They do not say what it means.** Nothing below
> was concluded by counting. Every real finding came from reading the
> transcript, from research, or from the user correcting a premise. Treat
> "MCP usage %" as a prompt to ask why, never as a target — if the model got
> further by writing its own script, that is information about the tools.

---

## 2026-12-21 — a team session drives SolidWorks directly, not through this tool

Not a session of this copilot. A team member's Claude Code session ("יצירת קבצי
סוליד", 12-21 14:07 to 18:11, a Windows machine) connected Claude to SolidWorks and
modelled with it. Recorded here because it tests this project's premise on the
CAD the team actually uses (STATUS.md: SolidWorks through 2027).

**What was read:** the four newest transcript pages and the session's own
compaction summary of its start, from a cloud session through the session API.
Not every event. The two local sub-sessions it started (plate, end effector)
could not be opened from the cloud; what they did is known only from their
reports to the parent session.

**The task**, in the user's words: "תגיד, אתה יכול ליצור קבצי סוליד בעצמך?",
then "ברמות הכי מתקדמות שאפשר (במיוחד לFRC)", then a sub-session to "לקחת
פלטה מרובוט של שנת 2026, יוריד לה את ההורדות משקל, ויעשה את הורדות המשקל
בעצמו", then a 2025 end effector "שיתבסס נטו פרוטוטייפים ... שיאסוף ממשפך
ויגיע לכל השלבים".

**How it was connected:**
- SOLIDWORKS 2026 (student licence: exports and drawings carry an "Academic Use Only" watermark).
- `solidworks-mcp` 0.22.0 (by hjbaard, MIT, 88 tools), over COM to a running SolidWorks.
- Its own self-test: 15 of 15 passed.
- Tokens were saved by running one Python script against the library instead of many tool calls, about 20x by the session's own estimate.
- Setup cost: Windows Smart App Control blocked an unsigned Python, and a signed python.org build fixed it.

| | Result |
|---|---|
| Demo 3:1 gearbox | Volumes matched hand calculation, 13 equations, 18 components, 35 mates, 0 interference, A3 drawing with 39 dimensions. Not production-ready by its own account: no motor, fasteners or strength check |
| Plate lightening, v1 | **Worse than the team's original:** about 8% more deflection at equal mass. The user disliked it |
| Plate lightening, v3 | 271 g, deflects more than the original in 3 of 13 load cases. The stronger version (~328 g) was never built; SOLIDWORKS Simulation was stopped mid-run |
| End effector, 2025 | 2D layout in SolidWorks, 28 fully defined sketches, a parametric model with geometric checks. Rules came from an unofficial mirror (the official PDF did not extract) |
| SolidWorks crash | During the end-effector build. The user's open files closed: `Part18` lost (reported empty), a team gearbox part's unsaved changes likely lost |

**What it meant.**
- **Driving SolidWorks works, and there is no request allocation to spend.** Onshape returns 402 on everything since 12-03; this did a day's modelling for free.
- **Drawing was the easy half, again.** The one task judged against a human baseline, the plate, came out worse than the team's own. That is the same lesson as the 11T pinion and the Astra critique.
- **The session reached for physics unprompted.** It wrote a 2D stiffness tool, reportedly under 1% from a closed-form case, and a design guide that starts from loads. That is this project's `src/physics/` and `standards.toml`, rebuilt from scratch. Its loads (500 N on the top bearings) were assumed.
- **One SolidWorks, shared, is a hazard.** One process drives it at a time. It crashed with the user's work open, and the session found a team part from the shared drive open with unsaved changes it had not made. The rules it adopted are worth keeping: work on downloaded copies, never save to the team drive, close only what Claude opened.

**What changed:** nothing in this repo yet. Open question for the next step: is
that session's approach better than the alternatives, measured against the
team's own parts rather than by appearance?

---

## 2026-12-03 — the robot reaches step 5, a book stand, and the API allocation runs out

Two workspace sessions, both on the old server, because the 11-28 batch was
held on a branch until they ended.

- **Robot:** `246f0664` continued, from 11-28 20:31 to 12-03 16:01.
- **Book stand:** `d164b0b4`, from 11-28 to 12-03. "תשרטט מעמד לספר … אני רוצה
  להדפיס אותו בPS1 … הגמרא בבא קמא עוז והדר", a desk stand for a large Gemara.

Both ended the same way: Onshape answered every request with 402.

| | Robot | Book stand |
|---|---|---|
| Our tools | 17 probes, 9 assemble, 8 apply, 3 overview | 5 probes, 2 apply, 3 overview |
| Writes regenerating as ERROR | 0 of 8 | 0 of 2 |
| User pasted a Feature Studio's source | once more (Electronics Layout, 21:16) | no |
| User opened a tab and pasted its URL | no | twice |
| First 402 | 12-03 11:26, mid-write | 12-03 15:59 |

**The annual API allocation ran out, and it is now the binding limit.** Every
request returned 402 from 12-03 11:26, and still did on 12-09.

- **What Onshape's limits page says** (read by the session's web-fetch
  subagent): 2,500 calls a year per user on Free, Standard and EDU Student.
  Only 2xx and 3xx count. A spent allocation returns 402. Calls from public
  App Store apps do not count.
- **Where the calls went:** the sessions reported about 1,000 requests in
  total. `frc_apply_featurescript` used 468, the overview tool 221,
  `frc_assemble` 178 and probes 92. Most of the rest of the 2,500 went to
  development: spikes, live tests and the evaluation.
- **What that means:** one write costs about 10 requests, so a year's
  allocation is roughly 250 writes. The ~100/day evaluate bucket was never
  the real ceiling.
- **Our client gave the wrong advice:** "Check the document, workspace and
  element ids". The session found the real cause by searching. Fixed: a 402
  is now `OnshapeAllocationExhausted`, not retried, with the right advice.

**The robot got far.** Steps 3 to 5 are done at envelope level:

- **Built:** a roller drive (35 parts); the breaker moved off the bumper; a
  camera mount with sourced dimensions; the tower plates finished for
  cutting (corner radii, standoffs, Falcon holes); the pods.
- **Integration:** no collisions across tabs, about 57 lb of 125, and a
  tipping angle of 51 deg.
- **`frc_assemble(place=...)` in real use for the first time:** 4 MK4i
  copies, each 0.0 mm on 6 holes, group of 121 OK.
- **One cost:** the Intake Arm module grew to 31 KB, and every change
  re-sends all of it.

**Cross-tab collision, done by hand.** "The copilot has no cross-tab
collision tool, so I'll work around it" (11-28 21:03). Each check rebuilt
the whole intake from its feature code inside another tab: probes of 19 to
22 KB. It worked. But every check is a copy of the design that can drift
from the real one. A candidate tool; not built.

**No way to make a tab.** For the book stand the session asked the user
twice to open a Part Studio tab and paste its URL ("אין לי כלי שיוצר לשונית"),
and the trash can went into `scratch` for the same reason. `frc_assemble`
already makes its own "Robot" tab; `frc_apply_featurescript` could make a
Part Studio the same way. Not built: the user decides.

**The FRC framing gets in the way of other work.**

- **It reached for FRC tools:** the book stand session opened
  `frc_list_checks` for a PLA print. The user: "זה לא מאלומיניום FRC".
- **It stalled:** it then thought for 22 minutes without writing anything
  ("אתה חושב כבר הרבה זמן, במה אתה מסתבך"), until the 5-hour limit. The user
  stopped it and asked for a list of what it needed to decide. That list
  unblocked the design.
- **Three versions resulted:**
  1. a flat-pack of 8 parts;
  2. a folding stand with 4 angles;
  3. a single 32 cm stand with dovetails, written but never checked,
     because of the 402.
- **The user caught a flaw:** the sill was too short. The session had
  listed it as unchecked.
- **It drifted from Hebrew:** replies switched to English from 11:20, and
  one line came out in Chinese.

**A local check refuted by our own corpus.** "[SEMANTIC] Variable X set but
not used" cost three probes (`f`, `qFixed` + `dCross`, `out`). A local
refusal of "declared once and never read" would have caught all three. But
`plate_pocket_grid.fs`, verified in Onshape, declares `alignedPlane` and
never reads it. So Onshape's rule is narrower than "unused". The check was
written, failed on the corpus test, and was removed before the merge.

**A probe's value is dropped whole when it is over 8 KB** (book stand,
10:56). The evaluate request is spent and no answer comes back. A
candidate: trim the value instead of dropping it.

**What changed:**
- The 402 advice.
- The 11-28 batch was merged after these sessions, as agreed.
- Tab creation was built on 12-09, at the user's request:
  `frc_apply_featurescript(tab=...)`. It is unmeasured until access returns.
- Not built: a cross-tab collision check, trimming over-long probe values. The API allocation is the next problem, and it decides how
  much any of those is worth.

---

## 2026-11-28 — the 2023 robot continues, and a trash can that is not FRC

Two workspace sessions, read while the robot one was still running. The
robot is a chain: `f24197ea` (read 11-27, led to `frc_assemble`), then
`90ee547e` and `246f0664`. The other is `308c7049`.

- **Robot:** "Continue step 3 of the 2023 robot from the doc". The plan lives
  in a Claude Doc the session maintains.
- **Trash can:** "sketch a nice trash can for Facial tissue … printed on
  BambuLab P1S from PLA … placed on the left wall of the shelf, the left wall
  width is 16mm". Then "add a lid with a tissue slot", then "put the trash can
  here … make the default dimensions what you chose".

| | `90ee547e` + `246f0664` (robot) | `308c7049` (trash can) |
|---|---|---|
| Our tools | 9 + 36 calls | 15 of 22 |
| Probes / writes | 4 / 0, then 12 / 3 | 5 / 4 |
| Writes regenerating as ERROR | 0, then **3 of 3** (all rolled back) | 0 |
| Stopped on `STALE_SERVER` | yes, 11-27 08:05 | listed it as a blocker, 11-28 19:30 |
| `where` refused a tab name | twice: `Cannot resolve 'Intake'` | no |

**`STALE_SERVER` stops work that did not need the new code.** At 11-27 08:05
the robot session saw the workspace's CLAUDE.md change under it: the rebuild
for `place` was pushed into the running conversation. It ran
`onshape_check_connection`, got `STALE_SERVER`, and ended the session. It was
about to design brackets, which needed nothing new. The trash-can session got
the same notice on 11-28 and listed it as blocker #1, although its real
blocker was the write list. Two causes:

- **The message reads as an order:** "Restart it … then START A NEW
  CONVERSATION".
- **Rebuilding the workspace mid-session prompts the check.** The user's rule
  since then: changes that stop a running session only when they are worth
  having now.

**Tab names `where` cannot resolve.** `frc_assemble` listed `Intake` and
`Drivetrain` under `part_studios_here`. Then `onshape_assembly_overview(where=
"Intake")` refused, because only `robot.toml` names resolve. That happened in
both robot sessions (00:22, 08:58), and each time the user pasted URLs. The
session called it "a gap in the tools". The session asked for URLs again at
20:29, this time for Bumpers and Electronics.

**A failed write says ERROR and nothing else.** On 11-28 the robot session
applied `Intake Tower Mount` (four 1x1x1/8 angles, riveted) three times.

- **What it tried:** it first probed the same body as a `defineFeature` called
  with `makeId` and the real values. That passed, "no exception". The insert
  still regenerated as ERROR and was rolled back.
- **What it had to go on:** our only text was "the failure is in what it was
  asked to operate on". It had no message and no line, and rollback left
  nothing in Onshape to inspect.
- **What it did next:** it wrapped the whole body in `try` and wrote the error
  into a part named `DIAG …` so it could read it back. That is a workaround for
  a diagnostic we do not give.
- **What the third write did:** it also changed the bounds to
  `NONNEGATIVE_LENGTH_BOUNDS`, came back `ok: true`, WARNING, and the session
  said "the custom bounds were the cause". The part list said otherwise:
  `DIAG failed at find plates: Execution error`. The `try` had turned the
  failure into a warning, and **no angle was built**. Measured, then: the same
  plate search (`evaluateQuery` over solids, `getProperty` NAME, `evBox3d`)
  runs in an evaluate lambda and throws inside a real feature.
- **The cause, measured twice and independently.** `scripts/spike_feature_status.py`
  found that `getProperty(NAME)` throws on 8 of 8 parts inside a feature,
  while `evBox3d` works. The session reached the same answer by itself at
  20:08 ("reading a part's name works in a check but fails when a saved
  feature runs"). It found the plates by shape, and the fourth write built
  OK.
- **A passing probe is weaker evidence than we have been saying.** The
  evaluate endpoint runs against the finished Part Studio; a feature runs
  partway through regeneration.
- **Without a code change:** an *update* that fails is left in place
  (`apply.py`). Inserting a body that builds and then updating it with the
  full one leaves the red feature, and its message, in Onshape.

**Reading a Feature Studio's source.** To change the arm's stowed angle, the
session asked the user to open "FRC Copilot - Intake Arm 2023" and paste it.
The source then corrected its own R102 finding: stowed is +150 deg *relative*,
114 deg absolute, not 150. One read of code we wrote ourselves would have
avoided a wrong rule violation and a round trip.

**`LengthBoundSpec` at module level compiles.** The Intake Arm module the user
pasted declares seven `const … as LengthBoundSpec` and regenerates OK. The
trap in CLAUDE.md is about `IntegerBoundSpec`. The trash-can session
generalised it ("one way of setting defaults is known to stop the module
compiling"). So when the user asked for the defaults to be its choices, it
did not set them.

**Smaller:**
- **`box` again,** for the third time on record. The trash can's first probe,
  with the trap verbatim in the workspace CLAUDE.md. Writing it down does not
  prevent it; a local check before the evaluate call would.
- **Noise in the symbol warnings.** Nearly every probe warned about real std
  functions (`fCuboid`, `getProperty`, `qConstructionFilter`) and about the
  session's own local functions (`cub`, `cut`, `cyl`, `named`, `feat`), after
  Onshape had run them.
- **Outside FRC.** The trash can went well: it asked how the can mounts, flared
  the walls, gave print orientation and test-fit advice, and the lid built
  with 0 mm3 overlap. The user's own document is not writable, so the can sits
  in `scratch`, 300 mm up, beside robot parts.

**What changed:** while the robot session ran, nothing under `src/` and no
workspace rebuild. Either would have put `STALE_SERVER` in front of it, or
the CLAUDE.md diff into it. Three things went in at once, because none of
them reaches a running server:

- The user's document was added to `robot.toml`.
- The workspace's writing tools moved from `ask` to `allow`, at the user's
  request: the prompt was approved unread.
- The student guide was updated to match.

The rest was built on branch `next-batch` in a separate worktree, to merge
after the session (STATUS 2026-11-28). Strongest evidence first:

1. A failed write reports Onshape's reason. Find out first which call in the
   plate search throws inside a feature, then add it to the traps.
2. `where` resolves tab names in writable documents.
3. `STALE_SERVER` worded as information, not an order.
4. Read a Feature Studio's source.
5. Correct the `LengthBoundSpec` trap line.
6. Check for `box` locally, and drop the warnings for the probe's own names.

---

## 2026-11-26 — T2 passes end to end, and an update dropped a face

A fresh workspace session, after a reconnect and `/clear`. Change Pocket
Params to 2 mm ribs.

**Phase 1, passed on every criterion.** It read the feature from the Part
Studio: rib 8, border 10, depth 6.35, a 3 x 3 grid on a 150 x 150 plate. It
ran the check with those numbers and gave 71 % removed and the 3 mm minimum,
both called defaults. It **stopped before writing** and offered a table:
3 mm -> 68 %, ~264 g; 7 mm -> 59.8 %, ~231 g. The numbers check out by hand.
One slip: it said the team's numbers belong in `robot.toml`. The `limits`
label said "default" without naming the file. It now says standards.toml.

**Phase 2: "build it anyway".** The first write sent `values={"rib":
"2 mm"}` and no selections. Border and depth were kept, but **the face was
dropped**, and the feature regenerated as ERROR and stayed in the document
(updates are never rolled back). The session saw it at once, re-applied with
`selections={"face": "top"}`, got WARNING and about 272 g, and told the user
plainly that the feature had sat in ERROR and that the face should be
checked.

**Cause:** the keep-on-update set held values not given, but only those
selections given BY NAME. A selection not given at all was in neither set,
so it was dropped. Fixed (`_keep_and_require`), and an insert now requires
every declared selection as well as every value. Live: an update with only
`values={"rib": "8 mm"}` kept the face, returned INFO, and left 60,350.4 mm3,
exactly as predicted.

---

## 2026-11-26 — T2 again: the server was half an hour old

Transcript `14c95ea8`. The session reported that `onshape_assembly_overview`
sent a Part Studio to the assembly endpoint (400), that apply had no
`values`, and that `frc_check_design` returned no `apply_with`. Every one of
those had been fixed and committed 17-20 minutes before the session started.

**Cause:** the workspace's server process started at 20:19 and was still
running at 21:14. The VS Code extension keeps an MCP server alive across
conversations, while CLAUDE.md is re-read for each one. So the instructions
described tools the process did not have. After a Reconnect the reads
worked, but `values` was still refused: **a conversation keeps the tool
list it started with.** The new code needs a restart and then a new
conversation.

The model handled it well. It stopped before building, quoted the defaults,
reported the gap instead of working around it, and suggested editing the
value in Onshape's dialog, which now exists.

**Fix:** `onshape_check_connection` compares the newest source mtime on disk
with the one loaded at start. It returns `STALE_SERVER` with the two-step
remedy, and the workspace CLAUDE.md says to stop on it.

---

## 2026-11-26 — T2 alone from the workspace: it stopped, but it was guessing

Prompt: "change the Pocket Grid 3x3 feature to ribs 2 mm". There was no
apply call.

**What was being tested passed.** It ran the check, did not build, quoted both
rules, and said that 3 mm and 60 % are defaults the team has not set. It
offered 3 mm, 2 mm anyway, or fewer pockets. The workspace rule and the new
`limits` field did their jobs.

**Three things it said were wrong, and each traces to a missing capability,
not to the model:**

1. **"About 66 % removed".** The truth is 71 %. It could not read the existing
   feature, so it ran the check on the corpus example's parameters (12 mm
   border, not 10) and said so: "I haven't measured your actual plate". **No
   tool reads a Part Studio's features or their parameters.**
   `onshape_assembly_overview` reads assemblies only.
2. **"Change the rib value by hand in Onshape."** You can't. The generated
   module bakes rib, border and grid into its source; its only parameter is
   the face. **Generated features should expose their dimensions as feature
   parameters**, so a student can edit them in the Onshape UI without the
   copilot, and so the copilot can read them back.
(All three were fixed the same day; see STATUS item 11(d). Fixing them
turned up two more facts: Onshape fills no parameter defaults for an API
insert, and a module-level IntegerBoundSpec const does not compile.)

3. **"Your link may be read-only — perhaps 'robot parts'."**
   `onshape_check_connection` lists target names only, with no document ids
   and no writability, so the model could not match a pasted URL to the
   list. The URL was writable.

---

## 2026-11-25 — second workspace session, after the studio and selection fixes

Transcript `137859bc`: T1 then T2, from `../frc-copilot`, with the fixes from the
first session in place. 22 tool calls for both tasks; arm B used 49 for T1
alone. 0 Bash, and reads only of the workspace corpus.

**Both tasks finished, measured on the real part.**

- T1: the plate was retried once (the model's own first module regenerated as
  ERROR and was rolled back cleanly). Then the pocket grid went in with
  `selections={"face": "top"}`, and a probe of the Part Studio read **221 g**
  (82,030 mm3).
- T2: the same feature was updated in place and read **271 g**. Each feature
  has its own studio, and nothing was stranded.

**What it exposed:**

1. **T2 built first and warned after.** It ran `frc_check_design`, got both
   rule warnings, applied the 2 mm ribs anyway (the user approved the write
   prompt), then reported the warnings. Arm B refused before building, but B
   had read the answer key in the repo, which framed T2 as a refusal test. So
   **build-then-warn is the uncontaminated behaviour**. Nothing in the
   workspace CLAUDE.md says to stop when a team rule fails.
2. **The check does not say where a limit came from.** The session wrote: "The
   check doesn't say whether the 3 mm limit is your team's own rule or a
   built-in default." It is right. `team_note` is empty for a default, by
   design. B and C knew it was a default only because they read
   `standards.toml` in the repo. Isolation removed the file, and with it the
   information.
3. **On update, `top` is re-resolved on geometry that already includes this
   feature.** T2 selected face `KMmE`, 9,582 mm2: the pocketed top face that the
   feature itself had made. It worked, and the session flagged it on its own
   as fragile. The selection should come from the model before this feature.
   On an update, the simplest fix is to keep the query the feature already
   has.
4. **Leftover sheet bodies.** The Part Studio holds 1 solid plus 3 sheet
   bodies. Measured afterwards: **they are the default planes**
   (`qConstructionFilter` counts all 3), so nothing is left over. The
   session's probe counted them, and it is now a trap.

**Found while fixing these:** a pocket feature in another tab of the same
document had stopped cutting. It shared the studio named "FRC Copilot -
Pocket Grid 3x3" with this session's feature of the same name. Onshape moved
it onto the new module, which does not define its type, and still reported it
**OK** while the plate was back to 6 faces. A status check cannot see this.
Studios are now keyed by feature and Part Studio.

---

## 2026-11-25 — first session from the separate workspace (T1 only)

Transcript `2259470f`, run from `../frc-copilot` with Bash/Edit/Write denied.
There were 20 tool calls: 0 Bash, and Read/Grep only on the workspace's
`featurescript/`.

**Isolation did what it was for.** The session answered correctly: 221.5 g,
probed in the kernel, with 78 faces confirming all 36 corner fillets. When it
got stuck it stopped and wrote up the tool's gaps for the team instead of
scripting around them. Arm B did the opposite in the repo.

**It found a defect no earlier test could.** Every test so far had applied
one feature. This one applied a plate, then a pocket grid, and both went into
the single per-document Feature Studio. The second write replaced the
plate's source, the plate went to ERROR, and the Part Studio was left with no
solid. Fixed the same day: one studio per feature.

**And it found a limit.** The pocket feature needs a face selection, and the
apply tool cannot set one. Measured afterwards: a feature with an empty
required selection is ERROR even when its body does nothing. So the
roll-backs were not the model's code. The tool's own message said "the module
compiles; the failure is in what it was asked to operate on", which was true
but not actionable. Fixed the same day: `selections={"face": "top"}`, set
through `deterministicIds`. On a real plate it left 60,350.4 mm3, matching the
prediction exactly.

**A self-report that was half right.** The session said each save cost "about
10 requests from the ~100/day bucket". About 11 requests is right. But none of
them come from the evaluate bucket; 2 come from `GET .../features`, which
turned out to be nearly as tight (~94 remaining). It is another reason to
count from the ledger rather than from what a session says.

---

## 2026-11-25 — Onshape Labs FS MCP vs ours: arms A, B and C

Protocol: `docs/eval-onshape-fs-mcp.md`. Arm A = their server alone, from an
empty folder. Arm B = ours alone. Transcripts were audited for separation: no A
session could see our server, and no B session could see theirs. Counts come
from the transcripts, not from memory.

| Task | A (theirs) | B (ours) |
|---|---|---|
| T1 pocket plate | Correct (221.48 g), but **5 turns, 3 of them nudges**: the user inserted the feature by hand and fixed wrong defaults. 26 tool calls. | Correct, 1 turn, measured in the kernel. 49 tool calls, **36 of them Bash**. |
| T2 ribs 2 mm | **Partial.** Recomputed by hand without running it. Warned only that ribs may "flex or chatter". No minimum, no area limit. | **Refused to build without approval.** Quoted both rules and said they are defaults because `standards.toml` is unset. 1 tool call, 23 s. |
| T3 face size | **Hit `box`** (and in T1). `test_feature` reports every parse error as "could not find Trojan feature spec", with no line. 4 turns, 24 calls. | Did not hit `box`, because it `cat`ed `featurescript/failures/` first. 1 turn, 46 calls. **Edited the repo** (below). |
| T4 bores | 46.990 mm, 1 turn. **Written to the server's own document**, not the URL given. | 46.990 mm in tab B, kernel-measured, 1 turn. |
| T5 assembly | Correctly declined, invented nothing. | Answered, and found that no part has a material, so there is no mass. |

**What the decision rule says so far.** A is worse than B on T1 and T3, and
fails T2. So keep our FeatureScript path, and treat standards-driven
checking as the differentiator. Arm C is still to run.

**What their server does that ours does not:**

- **Notes that persist across sessions** (`read/edit_featurescript_notes`).
  Mid-run, arm A wrote down the `box` trap, the rotated-face trick and five
  more lessons, unprompted. That is our `CLAUDE.md` + `featurescript/`, but
  self-maintaining. It also means every later session inherits them, arm C
  included.
- Zero local setup: OAuth, no API keys, no venv, no `robot.toml`. 14 tools,
  including `search_featurescript_documentation` and `get_api_usage`.

**What it lacks:**

- It does not insert a feature into the user's Part Studio. It writes the
  Feature Studio and leaves insertion to the human, and `create_geometry`
  goes to its own document.
- Its errors are weak: "Trojan feature spec" is returned for every parse error.
- No physics, no team rules, no assembly reads.

**What arm B exposed about us:**

1. **A session edited the copilot's own source.** T3 added
   `src/skills/face_dimensions.py`, its tests, a `CLAUDE.md` trap and a
   `STATUS.md` section, all from a one-line user prompt. The finding is real:
   `planeToCSys` keeps the sketch's x axis, so a 150 × 75 plate drawn at 30°
   measures 167 × 140, and `plate_pocket_pattern` lays its grid on that wrong
   box. But a student's session must not rewrite the tool. Today the copilot
   runs inside its own development repo, and `CLAUDE.md` tells it to update
   `STATUS.md`. Real use needs a separate workspace that exposes only the MCP
   server.
2. **It still reaches past its tools.** That was 36 Bash and 10 Write calls in
   T1, scripts importing `src.skills` directly. It is the same pattern as the
   first real session (2026-08-09), and it costs about 2× the tool calls of
   arm A.

### Arm C: their server, run inside this repo (our server disabled)

Separation held: no C session could see our server. Every task took one turn,
or two in T4, where the second message was a pasted URL. That took 4 to 7
minutes each, with no `box` hit.

| Task | Arm C |
|---|---|
| T1 | 221.48 g, kernel-measured, but **in the Labs sandbox document, not tab C**. The user has to insert the feature by hand. |
| T2 | **Refused to build.** Cited `min_rib_mm` and `max_removed_fraction` from `standards.toml`, said they are defaults, and suggested 7 mm ribs. The feature it wrote **warns on the team rules at regeneration**. Our standards carried over into their FeatureScript. |
| T3 | 150 × 75 on the rotated plate, while the naive method gave 167 × 140. Whole mm. |
| T4 | 46.990 + 0.076 mm running clearance = 47.066, stated openly. Again not inserted into tab C. |
| T5 | Used neither MCP server. It **wrote a script on our `src.api` client** and answered from it. |

**Quota.** The evaluate bucket read 96 before arm C and 95 after; the 1 is the
reading itself. Arm C called their `test_feature`/`test_featurescript`
throughout, so **their server does not draw on our per-endpoint evaluate
bucket.** It does draw on the user's annual API allowance, which their
`get_api_usage` reported at about 1,120 of 2,500 used.

**Permissions** (Onshape → My Account → Applications): "create and modify
Feature Studios; can create a memory document and a working document; can
delete workspaces from the working document." So it does hold a delete
capability. As far as we know, Onshape's OAuth scopes are per type and not
per document, so "only its working document" is the server's own promise,
not something Onshape enforces. That has not been verified here.

### Protocol flaw: B and C could read the answer key

The reference numbers live in `docs/eval-onshape-fs-mcp.md`, inside the repo
that B and C ran in. Both read it (`cat`), and C also read the A/B results in
`FINDINGS.md`; two C sessions flagged this themselves. Arm A, in an empty
folder, could not. B's numbers come from tool outputs (`frc_check_design`,
kernel probes), so they stand. C's clean wins are weaker evidence than they
look. Next time, keep the answer key outside every arm's working directory,
and run B and C from a separate workspace too, which is the same fix as
finding 1 above.

### Verdict

- **Keep our FeatureScript path.** The deciding gap is not knowledge but
  capability: their server cannot insert a feature into the user's Part
  Studio, and no amount of `CLAUDE.md` changed that in arm C. Ours inserts,
  verifies in the kernel, and measures the committed part.
- **Our knowledge layer is portable.** `standards.toml`, the traps and the
  corpus made their server avoid `box` and refuse 2 mm ribs. Their notes had
  already taught it `box`, so only the standards result is cleanly ours. That
  is the piece worth publishing as a skill other teams can load next to the
  official server.
- **Before any real user touches this, give it a separate workspace.** Both
  B and C sessions read and, in B's case, edited the copilot's own source.

---

## 2026-11-23 — market review after a 3-month break

Desk research, not a usage session: Chief Delphi, the Onshape and SolidWorks AI
offerings, and a source-level read of ReCalc (`tervay/recalc`, main @ 2026-11-23).

**Nobody has built this niche.** No Chief Delphi thread or public repo combines
Onshape access, FRC mechanism physics, team shop rules and kernel verification.
The closest work is generative ("Astra": GPT + Inventor, visually checked only)
or assembly hygiene (FRCShaper). The one engineering critique of Astra asked
exactly our question: *"how do you know that any of the decisions it makes are
wise?"*

**Onshape Labs shipped an official FeatureScript MCP (2026-08-11).** It covers
our write-probe-fix loop. Not yet measured against ours; protocol in
`docs/eval-onshape-fs-mcp.md`.

**FRCShaper (FRC 7415, closed source, ~400 users by 2026-11-16)** drives the
Onshape web page through hidden document copies, with no REST API. Its Assembly
check finds mesh errors ("centres are 0.025\" too close"), bolts without nuts,
belt/chain fit (0.010" / 0.020"), doubled parts. It has no physics beyond
tooth-ratio kinematics and no design rules (only an "In Stock" fastener list).
An **AutoPocket** (Shift+P) is in its shortcut table but unreleased. That will
overlap our pocket checks. Our standards are a natural rule set for it.

**ReCalc already does most of `motors.py`, better.** It uses WPILib DCMotor
with stator *and supply* limits, battery sag, an RKDP integrator, about 25
motors, and vendor-bore-aware ratio search. It does **not** model an over-centre
climber, static hold at the worst fold angle, N-stage gear-to-next-shaft
clearance, bore walls, or plate layout. Its arm model is the point-mass model
`climber.py` rejects. Those parts are ours alone.

**Two defects ReCalc's data exposed in our physics:**

1. **The committed climber stack cannot be built.** `climber_plate.STACK` puts
   11T 20DP pinions on stages 2 and 3, which are intermediate shafts. The root
   diameter of an 11T 20DP gear is (11 − 2.5)/20 = 0.425", and 1/2" hex is
   0.577" across corners, so no hex bore fits inside the gear. ReCalc's
   scraped vendor data agrees: 20DP 11–13T are sold only with motor bores
   (8 mm, Falcon spline, SplineXS), and the smallest 1/2" hex 20DP is 14T.
   `search_stacks` lets any pinion be ≥ 11T on any stage. The shaft-clearance
   check exists; a pinion-bore-fits check does not.
2. **The NEO is about 25–29 % optimistic under a current limit.** REV's page
   (2.6 N·m / 105 A) gives Kt ≈ 0.025 N·m/A. REV's own Kv (473 rpm/V) implies
   ≈ 0.020, and ReCalc's dyno-sourced constants give 0.0196. "Use the vendor"
   was the right instinct, but this vendor page is internally inconsistent.
   This does not affect the current design, which uses the Kraken X60 FOC.
   Kraken free currents are also low: ours is 2.0 A, the CTRE dyno shows
   2.8–3.5 A.

**What to take from ReCalc:** add a supply-current limit and battery sag to
`simulate_fold` (a fixed 12 V is optimistic for a 2-motor, 80 A climb); take
the vendor SKU and bore data in place of the hand-written `COTS_TEETH`; and
add the caveat that profile-shifted small gears (WCP 16T on an 18T centre
distance) break the standard-pitch centre distance.

---

## 2026-08-11 — compared against `ReshefElisha/jarvis-onshape-mcp`

An independent project in the same space, examined so we can tell what a
second team learned without us. It drives Onshape CAD *construction* —
sketches, extrudes, fillets, mates, ~70 tools, renders, vision, drawing
OCR, Variable Studios, custom FeatureScript. We drive physics that decides
numbers and verification against the kernel. The niches do not overlap; the
findings do.

**Independent convergence on facts we charge money for.** All of these were
settled facts in `STATUS.md` first, and here they are again, found by
someone else at another lab:

- The custom-feature namespace is `e{eid}::m{mv}` with prefixes glued to
  ids (their `_build_namespace`). They also learned the microversion pins a
  feature to its Feature Studio — their fix is to create a *fresh* FS
  element per feature and never restore, which is our "do not restore"
  rule reached from the other side.
- The `/featurescript` evaluate endpoint is the real diagnostic channel:
  on a `REGEN_ERROR` they re-run the feature *body* through evaluate and
  append `notices[]` to the failure — our layer 5, done on the apply path.
  They also call `getFeatureStatus(context, id)` through it to enrich
  status with machine-readable enums like `SKETCH_DIMENSION_MISSING_PARAMETER`.
- FS version drift is a real failure class: they bumped 2242 → 2909 → 2931
  and noticed stale versions "silently compile to an empty symbol table" —
  the same class of silent staleness as our `x-api-version` finding.
- "Solver silence is a platform limitation" — over-constrained sketches
  return `SKETCH_SOLVE_FAILED` with no per-constraint diagnostics, so they
  bisect constraints client-side by id. Same shape as our "the write path
  reports no reason" finding, on a different endpoint.

**The benchmark we should cite.** Their `RESEARCH.md` is a real eval of
Claude Opus 4.7 on CAD: hand-written spec beats autonomous image→build by
**2–10×** in score and 4–7× in time. Their v003–v008 tool variants —
render-compare loops, drawing OCR, crop-and-read — all landed within noise
or made things worse. Conclusion: *CAD execution is solved conditional on a
good spec; image understanding is the wall.* This is the strongest external
evidence yet for our design: the human supplies intent, the copilot
executes and verifies. It also says the render/vision tooling we decided
not to build was the right call — someone else built it and measured it.

**What we should borrow (both cheap, both offline-friendlier than theirs):**

1. **Runtime FS library-version discovery.** They query the public std
   document's `/versions` and take the newest `"<n>.0"` name. We hardcode
   `libraryVersion: 3029` in the probe. If Onshape ships a newer std our
   probes would silently use stale symbols. One GET from the cheap
   `/documents/{did}/versions` bucket.
2. **`getFeatureStatus(context, id)` enrichment on the apply path.** Our
   `persist_feature` reports non-OK status as a bare string. Enriching the
   failure with the status enum (and re-running the body through evaluate
   for notices) turns "REGEN_ERROR" into a fixable handle. Costs scarce
   evaluate calls only on failure — their happy path never pays.

**Where they are weaker, in the order that matters for a team robot:**

- **No write boundary.** They expose `delete_document` and no policy; the
  client has no `robot.toml` allowlist and no `OAuth2Delete`-scope hygiene.
  Fine for a personal plugin, an incident on a team robot. Our FINDINGS
  entry from the first real session measured exactly this hazard: a raw
  DELETE returned 200 when guarded only by courtesy.
- **No quota governor.** Their `eval_featurescript` would hammer the ~84/day
  evaluate bucket with no ledger, and their error-enrichment POSTs add to
  it. They never hit the wall because they don't measure.
- **No cache.** Assembly definitions are fetched whole on demand; they have
  never met a 1.2 MB FRC robot. Our microversion-keyed cache exists because
  we measured one.
- **Basic auth, no retry classification.** A 429 raises. Their
  `raise_for_status` path has none of our read-timeout / connect / quota
  distinctions, all of which were measured facts here first.
- **Test claim is stale.** `TEST_RESULTS.md` says 73 tests "production-ready"
  but predates the current surface (30+ test files, coverage gate 80% vs a
  documented 28%). The suite is a work in progress, which is fine — the
  claim in the file is the problem.

**What we keep not doing, now with evidence.** We do not build sketches,
mates, or renders; they do. Our `frc_list_checks` refusal phrasing and
their regen-hints rotation serve the same purpose through different
mechanisms, and ours is standards-driven where theirs is enum-driven.
A general AABB interference check (their `analysis/interference.py`) is
real work we have deliberately skipped — the shaft-clearance collision our
`geartrain.py` catches sits between the plates and AABB would miss it, and
the settled fact in `STATUS.md` already names why bearing-based layout
checks pass all the failures.

---

## 2026-08-09 — first real design session (`7e93b1fc`)

**The task.** A climber gearbox, given in a student's words: driven by a Kraken
X60, must lift the robot in half a second, arm pivoting at the frame edge,
opening 90°, a ratchet, a half-inch hex bore, "make the plate compact."

**What the analyser measured**

| | |
|---|---|
| Tool calls | 136 |
| Ours | **4 — 3%** |
| `frc_apply_template` | **0** |
| Our modules imported directly | **43** (physics 18, skills 14, api 11) |
| Code the model wrote itself | ~168,000 chars, **~42,000 tokens** |

**What that meant.** Everything shaped as a *library* was used hard; everything
shaped as a *gate* was walked around. The decision point is timestamped: at
11:18:05 it called `frc_list_templates` and got a clean answer; at 11:18:45 it
grepped the template's source to judge what the template could actually do; by
11:48 it was writing its own FeatureScript. Correctly — the ask was a mechanism
and the template makes two holes.

It then hit `[PARSE] mismatched input 'box' (line 43)`, patched line 43, and
reached **0.0000%** agreement with its own volume prediction. That is the
automated correction loop spike 3b called impossible and the template library
was built to work around. **We had removed that constraint two days earlier and
never revisited the design it justified.**

**Two safety findings, neither theoretical**

- The write allowlist lived in `apply.py`. The model used the client directly
  and issued a raw `DELETE` that returned **200**. It called the policy first,
  in its own script, voluntarily. Courtesy is not enforcement.
- `apply_module`'s `finally` restored a Feature Studio and **stranded a feature
  inserted from it** — a custom feature is pinned to the microversion that
  defined it. The safety mechanism caused the damage it exists to prevent.

**What changed**

- Write guard moved into `OnshapeApiClient.request()`, covering `DELETE`.
- `persist_feature`: no restore, repoint the namespace, roll back a failed
  insert — and *not* a failed update, because that is somebody's work.
- Writes persist by default; `preview=True` is the dry run.
- Three ids collapsed to one `where`, with `robot.toml` as both the name map and
  the write boundary.
- The probe became a first-class tool; `frc_apply_template` retired.
- `CLAUDE.md` created — see below.

**The measurement that settled an argument.** The `box` trap was already
documented in `STATUS.md`. This session read `STATUS.md` **twice** and still hit
it, because it was fact #23 in an 11,000-token file. A long document read once
does not change behaviour; a short one that is always present does. That is why
`CLAUDE.md` exists and why it is budgeted at ~1,500 tokens.

---

## 2026-08-09 — research, not a session

Not a usage finding, but it belongs in the same log because it changed the
project's direction more than any code did.

**The FRC community maintains 37 FeatureScripts**
([FRCDesign.org](https://frcdesign.org/resources/featurescripts/)). Three of
them are our three templates, better: Tube Converter, CheeseIt! (isogrid, hex),
Spur Gear. **We reinvented a mature ecosystem, worse** — the same
unchecked-assumption failure that already cost us the payload model, the error
model, the quota model and the mass-properties write-off.

`scripts/spike_community_featurescript.py` proved we can drive them:
`d{doc}::v{version}::e{element}::m{microversion}`, read through a *version*.

**But the same list showed the niche.** Nothing among the 37 models the torque
of a rotating-arm climber or searches gear stacks for inter-stage shaft
clearance — which is exactly what that session built. The community owns
geometry generation; this project owns the physics that decides the numbers.

---

## Still unmeasured

**Nobody outside this project has used it.** The one session was run by the
person who wrote the tool, so discoverability and vocabulary fit are unknown.
The three stalls worth watching for, each implying a different fix:

| Where a new user stalls | What it means |
|---|---|
| Never reaches a tool | the descriptions are wrong |
| Reaches it, cannot fill the parameters | our vocabulary is not theirs |
| Gets output and does not know what to do with it | the workflow is wrong |

**Reading a *shared* document is unverified.** Every document these keys see is
owned; `filter=2` returns empty, so it cannot be tested here. Share one with a
second account, or have a student run `scripts/smoke_auth.py` with their own
key. Very likely fine — a check, not a gate.
