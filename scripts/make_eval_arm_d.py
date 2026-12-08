"""Build the workspace for arm D of the Labs FS MCP evaluation.

    ./.venv/Scripts/python.exe scripts/make_eval_arm_d.py            # ~/Desktop/arm-d
    ./.venv/Scripts/python.exe scripts/make_eval_arm_d.py <folder>

Arm D runs both servers at once: Onshape Labs' official server writes and
tests FeatureScript, ours checks it against the team's rules, inserts it into
the user's Part Studio and measures it. Protocol: docs/eval-onshape-fs-mcp.md.

It starts from the team workspace (`make_workspace.build`) and changes four
things, each for a measured reason:

  .mcp.json      Onshape keys and robot.toml come from the environment, so the
                 arm runs on a second Onshape account. The main account's
                 annual API allowance ran out on 2026-12-09. The key fields are
                 left as placeholders for the user to paste into; a re-run
                 keeps whatever was pasted. `load_dotenv` does not override
                 variables already set, so the repo's `.env` stays unused.
  settings.json  The Labs server is allowed, not denied. The second account
                 holds only the eval document, which bounds its account-wide
                 permissions (it can delete workspaces; FINDINGS 2026-11-25).
                 Reads of .mcp.json (the keys) and of fs-mcp-eval/ (the answer
                 key and earlier results; arms B and C read theirs) are denied.
  CLAUDE.md      A section that says which server does which step. Without it
                 arm C left every result in the Labs sandbox document.

The folder must not be ../frc-copilot: rebuilding that one pushes a CLAUDE.md
diff into running sessions.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from make_workspace import DEFAULT_TARGET, build, posix_rule_path  # noqa: E402

EVAL_DIR = Path.home() / "Desktop" / "fs-mcp-eval"
DEFAULT_ARM_D = Path.home() / "Desktop" / "arm-d"
MANIFEST = EVAL_DIR / "D" / "robot.toml"
KEY_NAMES = ("ONSHAPE_ACCESS_KEY", "ONSHAPE_SECRET_KEY")
PLACEHOLDER = "PASTE-FROM-THE-SECOND-ACCOUNT"

ROUTING = """
## Two FeatureScript servers in this workspace

This workspace also connects Onshape Labs' official FeatureScript server
(`onshape-labs`). For FeatureScript, this section replaces "everything goes
through the `frc-cad-copilot` tools" above. Each server does what the other
cannot:

1. **Write and test with `onshape-labs`**: `search_featurescript_documentation`,
   `test_featurescript`, `test_feature`. Its tests do not spend the copilot's
   ~100/day evaluate bucket.
2. **When `test_feature` says "could not find Trojan feature spec"**, that is
   any parse error, with no line. Send the body once to
   `frc_probe_featurescript`, which reports line and column.
3. **Check before building**: `frc_check_design`. The rule above is
   unchanged: when it warns, stop and ask.
4. **Build with `frc_apply_featurescript`**, passing the full module text.
   `onshape-labs` cannot insert a feature into the user's Part Studio, and its
   `create_geometry` writes to its own document. A result that exists only in
   the Labs document is not done.
5. **Measure what was built** in the user's Part Studio, not in the Labs
   document.

If `onshape-labs` is not connected, write and test with
`frc_probe_featurescript` instead.
"""


def pasted_keys(mcp_path: Path) -> dict[str, str]:
    """Keys the user already pasted into an earlier build, so a re-run keeps them."""
    if not mcp_path.is_file():
        return {}
    env = json.loads(mcp_path.read_text(encoding="utf-8"))["mcpServers"][
        "frc-cad-copilot"].get("env", {})
    return {k: env[k] for k in KEY_NAMES if env.get(k) and env[k] != PLACEHOLDER}


def build_arm_d(target: Path) -> list[Path]:
    if target.resolve() == DEFAULT_TARGET.resolve():
        raise SystemExit("arm D must not reuse the team workspace")
    keep = pasted_keys(target / ".mcp.json")
    written = build(target)

    mcp_path = target / ".mcp.json"
    mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
    env = mcp["mcpServers"]["frc-cad-copilot"]["env"]
    env["FRC_ROBOT_MANIFEST"] = str(MANIFEST)
    for name in KEY_NAMES:
        env[name] = keep.get(name, PLACEHOLDER)
    mcp_path.write_text(json.dumps(mcp, indent=2) + "\n", encoding="utf-8")

    settings_path = target / ".claude" / "settings.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    perms = settings["permissions"]
    perms["deny"] = [r for r in perms["deny"] if r != "mcp__onshape-labs"]
    perms["deny"] += ["Read(./.mcp.json)", f"Read({posix_rule_path(EVAL_DIR)}/**)"]
    perms["allow"].append("mcp__onshape-labs")
    settings_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")

    claude_path = target / "CLAUDE.md"
    claude_path.write_text(
        claude_path.read_text(encoding="utf-8").rstrip() + "\n" + ROUTING,
        encoding="utf-8")
    return written


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ARM_D
    for path in build_arm_d(target):
        print(f"wrote {path}")
    missing = [k for k in KEY_NAMES if k not in pasted_keys(target / ".mcp.json")]
    if missing:
        print(f"\nPaste the second account's keys into {target / '.mcp.json'} "
              f"({', '.join(missing)}).")
    if not MANIFEST.is_file():
        print(f"No manifest yet at {MANIFEST}: writes will be refused until it exists.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
