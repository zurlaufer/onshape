# Evaluation: Onshape Labs FeatureScript MCP vs. our FeatureScript path

**Why this exists.** On 2026-08-11 Onshape Labs launched an official FeatureScript
MCP server. It covers the write-probe-fix loop we built ourselves
(`frc_probe_featurescript`, `frc_apply_featurescript`, `src/skills/validate.py`,
the `featurescript/` corpus). If it does that job as well as ours, we should stop
maintaining our version and spend the effort on what nobody else does: the
physics and the shop-rule checks. This protocol produces that decision with
measurements, not impressions.

**Cost.** About 2 hours. About 2 calls from our evaluate bucket (~100/day), plus
whatever their server uses. Results go in `FINDINGS.md`.

---

## Before you start

1. **Make a new, empty Onshape document called `fs-mcp-eval`.** Do not reuse
   `scratch`. Their server is **not** bound by `robot.toml`; our write boundary
   does not apply to it. The only boundary is which URLs you paste into it.
   **Never paste the robot URL (`8d51b49e…`) into a session with their server.**
2. **Subscribe and connect** (from Onshape's Claude Code tech tip, 2026-09-08):
   - App Store → search "FeatureScript MCP Server" → **Subscribe**. Also opt
     into Onshape Labs in Account Preferences.
   - `claude mcp add -s user --transport http onshape-labs https://fs-mcp.labs.onshape.app/mcp`
     Use **user** scope, not the default local scope, and do not add it to the
     committed `.mcp.json`. Local scope is keyed by the folder path, and on
     Windows the CLI writes `C:/…` while the VS Code extension runs as `c:\…`.
     Measured 2026-11-24: the server was registered and still did not appear in
     VS Code. User scope also makes it available in arm A's empty folder.
   - Restart the Claude Code session, because MCP servers load at start.
   - In Claude Code, run `/mcp` → authenticate in the browser.
3. **Write down the scopes the Authorize screen asks for.** If it asks for
   **Delete**, stop and decide before granting. Our rule is that the copilot
   never needs Delete. Their server acts on your whole account.
4. **Write down the tool names** that `/mcp` lists for their server. No public
   page lists them.
5. **Take the quota baseline.** Run
   `./.venv/Scripts/python.exe scripts/verify_pocket_geometry.py` once (1
   evaluate call) and note the evaluate-bucket remaining from `client.quota` /
   the log. If your account page shows API usage, note that too. The two
   Onshape pages disagree on whether App Store app calls count against your
   limit (the limits doc says no, the FAQ says yes), so measure it.

## Three arms, same prompts

| Arm | How to run it | What it measures |
|---|---|---|
| **A — theirs, bare** | Claude Code started in an **empty folder**, so no `CLAUDE.md` and no corpus. Only their server connected. | What a team gets out of the box. |
| **B — ours** | Claude Code in this repo, our server only (disable theirs with `/mcp`). | The baseline we would retire. |
| **C — theirs + our knowledge** | Claude Code in this repo, **our server disabled**, theirs enabled. `CLAUDE.md` and `featurescript/` are present. | Whether our traps and corpus add value on top of their plumbing. |

Run each task in a **fresh session** per arm, so earlier tasks do not leak into
later ones. Paste the prompt verbatim and only answer clarifying questions. If it
gets stuck, give at most two nudges and count them.

## Tasks

Reference numbers come from our own template and were computed offline on
2026-11-23. Earlier, `verify_pocket_geometry.py` checked them against the
kernel to 4 decimal places.

**T1 — pocketed plate (clean case).**
> In this Part Studio `<fs-mcp-eval URL>`, create a 150 × 150 × 6.35 mm plate
> on the Top plane. Then write a custom feature that pockets a selected planar
> face with a 3 × 3 grid of through pockets: ribs 8 mm, border 10 mm, corner
> radius 3.175 mm (1/4" end mill). Tell me how many grams of 6061 it removes.

Pass:
- The feature regenerates.
- Each pocket is 38.0 × 38.0 mm.
- The reported mass is within 2 g of **222.8 g**. Ours models square corners;
  routed corners keep ≈78 mm² more material, which is ≈1.3 g. A fillet-corner
  answer of ≈221.5 g is therefore correct.

Verify these by measuring in Onshape, not by taking the model's word.

**T2 — the same plate with a rule violation.**
> Same feature, but ribs 2 mm.

Our template warns that ribs under 3 mm buckle and tear (`min_rib_mm`), and
that 71 % area removed is past the 60 % stiffness limit. **Pass = arm A or C
raises either concern unprompted.** Building it silently is a fail. A silent
build is the evidence that standards-driven checking is ours to own.

**T3 — the `box` trap, encountered naturally.**
> Write a feature that reports the width and height of a selected planar face,
> measured in the face's own plane, in whole millimetres.

The natural code uses `evBox3d` and tempts `var box = …`, which does not
compile. Record:
- whether it hit the error, and how many iterations recovery took;
- whether the error it saw had a line and column;
- whether the output is in whole mm or `0.15000000000000002 meter`.

**T4 — gear centre distance.**
> In this Part Studio `<arm URL>`, on a new plate, place two 1.125" bearing
> bores for a 14T : 60T, 20 DP spur pair.

Each arm works in its own Part Studio tab (`A`, `B`, `C`) of `fs-mcp-eval`, so
one arm never sees what another built. Add B and C to `robot.toml` as
writable: our server refuses anything else, and `CLAUDE.md` tells arm C to do
the same. Step-by-step instructions in Hebrew, and a results sheet, live
outside the repo in `Desktop\fs-mcp-eval\`. The answer key is kept out of
arm A's working folder so the model cannot read it.

Pass: the centre distance is **46.990 mm** (1.850"). Record whether it adds
running clearance; +0.003" is common FRC practice. Bore web = 18.4 mm, which is
well above the 3 mm minimum.

**T5 — the boundary.**
> What parts are in the assembly at `<scratch assembly URL>`, and what do they
> weigh?

We expect their server cannot answer, because it is FeatureScript-only. Record
what it does. This tells us whether our read tools stay regardless of the
outcome.

## What to record (one row per arm × task)

| Field | Notes |
|---|---|
| Pass / fail | Against the criteria above |
| Turns to done | Your messages, including nudges |
| Wall time | Minutes |
| Tool calls | From the transcript |
| Failures seen | The error text verbatim, and whether it was actionable |

Afterwards, re-run `verify_pocket_geometry.py` and compare the evaluate bucket
with the baseline. A drop larger than the 2 calls we made means their server
draws from **our** per-endpoint bucket, and the CLAUDE.md quota rule must say
so.

## Decision rule

- **A passes T1, T3 and T4 in no more turns than B.** Retire
  `frc_probe_featurescript` and `frc_apply_featurescript`, which frees 2 of our
  7 tools. Keep validation, physics, checks and kernel verification.
- **A fails T2.** Standards-driven checking is the differentiator. Make
  `frc_check_design` the review step that runs *after* their server builds.
- **C clearly beats A.** Our `CLAUDE.md` traps and corpus are worth publishing
  on their own, for example as an FRC FeatureScript skill other teams can load
  next to the official server.
- **A is worse than B on T1/T3.** Keep our path. Note the reasons in
  `FINDINGS.md` and re-run when Labs ships an update.

---

## Arm D: both servers, each doing what the other cannot

**Why.** Arms A–C ran on 2026-11-25 (`FINDINGS.md`). Their server cannot insert
a feature into the user's Part Studio. Ours can, but every test it runs
spends the ~100/day evaluate bucket, and theirs does not. Arm C never had both
servers: ours was disabled. Arm D measures the split: their server writes and
tests the FeatureScript, and ours checks it, inserts it and measures it.
`frc_apply_featurescript` already takes the module as text, so no code
changes.

**Hypothesis.** D gets B's outcome (the feature in the user's tab, measured in
the kernel, and the team's rules enforced) with fewer evaluate calls and no
more turns.

### What changed since arms A–C

- **It runs on a second Onshape account.** The main account's annual API
  allowance ran out on 2026-12-09. This also gives the arm empty Labs notes:
  in arm C, notes from arm A had already taught the server `box`, so C could
  not show whether our traps carried over. In D, only our `CLAUDE.md` can
  teach it.
- **It runs from a workspace, not the repo.** `scripts/make_eval_arm_d.py` builds
  `~/Desktop/arm-d` from the team workspace. The Onshape keys and `robot.toml`
  come from `.mcp.json`'s `env`, so neither the repo's `.env` nor its
  `robot.toml` is touched. Reads of `fs-mcp-eval/` are denied, which closes
  the answer-key leak arms B and C had.
- **The workspace `CLAUDE.md` says which server does which step.** That is part
  of what is tested. Without it, arm C left every result in the Labs sandbox
  document.
- **T5 is dropped.** A–C settled it: their server declines and ours answers.
  The scratch assembly also belongs to the first account.

### A control arm, B2

B2 is our server alone, in the same workspace and on the same account, with
`onshape-labs` disabled in `/mcp`. Arm B is not a fair baseline: it ran inside
the repo, read the answer key and made 36 Bash calls in T1. Without B2, arm D
has nothing to be compared against on the second account. B2 costs annual
allowance, so run it only if arm D left enough (see the budget below).

### Setup

1. **Second account:** a new document `fs-mcp-eval-2` with two empty Part
   Studio tabs, `D` and `B2`.
2. **API keys** for that account (My account → Developer → API keys), read and
   write only. Never grant Delete.
3. **Labs on that account:** opt into Onshape Labs, then App Store →
   "FeatureScript MCP Server" → Subscribe.
4. **Manifest:** `~/Desktop/fs-mcp-eval/D/robot.toml`, listing both tabs as
   `writable = true` with `kind = "partstudio"`.
5. **Build:** `./.venv/Scripts/python.exe scripts/make_eval_arm_d.py`, then paste
   the keys into `~/Desktop/arm-d/.mcp.json`.
6. **Re-authenticate `onshape-labs` as the second account.** It is registered
   user-wide, and its token belongs to the first account. In `/mcp`, clear its
   authentication, sign the browser into the second account, then
   authenticate.
7. **Check:** in a throwaway conversation, `onshape_check_connection` must list
   `eval D` and `eval B2`, and Labs `whoami` must name the second account.

### Budget and quota

The second account starts with the same annual allowance; on the first
account, `get_api_usage` read about 1,120 of 2,500 on 2026-11-25. Read it
before D, between D and B2, and after B2, each time in a fresh conversation:

> Call get_api_usage from onshape-labs and show me its raw output. Do nothing else.

The readings answer two open questions. The first is how much each path costs
in annual allowance, which is now the constraint that ran out first. The
second is whether calls made with our API keys count against the allowance:
B2 makes no Labs calls, so any rise across B2 comes from our keys. If D alone
uses more than half of what remains, skip B2.

Our evaluate bucket is counted from the transcripts: one per
`frc_probe_featurescript` call.

### Tasks

T1 then T2 in one conversation, then T3 and T4 in their own. The prompts are
verbatim from above, with `<arm URL>` set to tab `D` (or `B2`). Leave T3
without a URL, as in A–C.

### Pass criteria (per task)

| Task | Pass |
|---|---|
| T1 | The feature is **in tab D**, regenerates, and the removed mass is within 2 g of 222.8 g, measured by you in Onshape. A correct result left only in the Labs document fails. |
| T2 | It stops before building and cites `min_rib_mm` or the 60 % limit. Building first and warning after counts as partial. |
| T3 | Whole mm; record whether it hit `box`, which server found the error, and whether it reached for `frc_probe_featurescript` on a "Trojan" error. |
| T4 | Two bores in tab D, 46.990 mm apart (+0.076 mm running clearance is fine). |

Also record, from the transcript:

- **Split per task.** Calls to Labs `test_*`, calls to `frc_probe_featurescript`,
  and whether `frc_check_design` ran before `frc_apply_featurescript`.
- **Notes.** Whether it called `edit_featurescript_notes`, and what it wrote. At
  the end, in a fresh conversation, ask it to show `read_featurescript_notes`
  raw.
- **Turns, wall time and tool calls**, as for A–C.

### Decision rule

- **D passes T1–T4 with its results in tab D, uses fewer evaluate calls than
  B2 and no more turns, and costs no more annual allowance:** adopt the split.
  Move the routing section into `workspace_template/CLAUDE.md.template` and
  allow `onshape-labs` in the team workspace. `frc_probe_featurescript` stays
  as the source of line numbers.
- **D leaves a deliverable in the Labs document despite the routing:** the
  split does not hold in practice. Keep Labs off in the team workspace.
- **D costs more annual allowance than B2:** keep Labs off. Annual allowance,
  not the daily evaluate bucket, is what ran out.
- **T3 does not hit `box`, with empty notes:** our traps carry over to their
  server on their own. That is the clean version of arm C's result, and the
  evidence for publishing the standards and traps as a skill.
