"""Remove what the copilot made, and only that.

WHY THIS EXISTS. Cleaning up after the copilot was always the user's job: a
module copy flagged "NOT IN PLACE: delete this instance by hand", a feature
built in the wrong document, a trial that is no longer wanted. The user
asked on 2026-11-28 for the copilot to remove what it made itself. Onshape
keeps every change in the document's history, so a removal can be restored
from there.

WHAT COUNTS AS THE COPILOT'S. Provenance comes from Onshape, not from the
request:

  * In a Part Studio, a feature whose code lives in a Feature Studio named
    "FRC Copilot - ...". Only `frc_apply_featurescript` writes those.
  * In an assembly, an instance held by the "Robot (copilot)" group. Only
    `frc_assemble` puts instances there.

Anything else is refused by name, so a student's own feature can never be
removed by a misheard request.

WHAT IT CANNOT DO. Remove a whole tab. Measured 2026-11-28: `DELETE
/elements/...` returned 403 with a Write-scoped key, while removing an
assembly instance returned 200. A tab needs OAuth2Delete, which this project
never grants (CLAUDE.md), so tabs stay a manual job.

No `print()` — stdout is the MCP protocol channel.
"""

from __future__ import annotations

import logging
from urllib.parse import quote

from .apply import COPILOT_STUDIO_NAME
from .assemble import GROUP_NAME, _group_feature, _group_members

logger = logging.getLogger(__name__)

__all__ = ["remove_features", "remove_instances", "HISTORY_NOTE", "TABS_NOTE"]

HISTORY_NOTE = ("Onshape keeps every change in the document's history (the clock "
                "icon, top right), so anything removed here can be restored there.")
TABS_NOTE = ("Whole tabs cannot be removed: Onshape refuses that without the "
             "delete permission, which the copilot does not hold. Delete a tab "
             "by hand if you want it gone.")


def _pick(names: list[str], available: dict[str, list[dict]]) -> tuple[dict, dict]:
    """Each requested name to the one item it names, or a reason it does not."""
    chosen: dict[str, dict] = {}
    refused: dict[str, str] = {}
    lowered: dict[str, list[dict]] = {}
    for key, items in available.items():
        lowered.setdefault(key.strip().lower(), []).extend(items)
    for name in names:
        hits = available.get(name) or lowered.get(name.strip().lower()) or []
        if not hits:
            refused[name] = "no such name here"
        elif len(hits) > 1:
            refused[name] = f"{len(hits)} items have this name; remove the others by hand"
        else:
            chosen[name] = hits[0]
    return chosen, refused


async def remove_features(client, *, base: str, part_studio_id: str,
                          studios: dict[str, str], names: list[str],
                          preview: bool = False) -> dict:
    """Remove features the copilot applied from one Part Studio.

    Args:
        base: "d/{did}/w/{wid}".
        studios: Feature Studio element id -> tab name, from the tab list.
    """
    path = f"/partstudios/{base}/e/{part_studio_id}/features"
    data = (await client.get(path)).json()
    features = data.get("features") or []
    by_name: dict[str, list[dict]] = {}
    for feature in features:
        by_name.setdefault(str(feature.get("name", "")), []).append(feature)
    chosen, refused = _pick(names, by_name)

    for name, feature in list(chosen.items()):
        studio = str(feature.get("namespace", "")).split("::")[0]
        source = studios.get(studio[1:], "") if studio.startswith("e") else ""
        if not source.startswith(COPILOT_STUDIO_NAME):
            refused[name] = ("not made by the copilot: its code is not in an "
                             "\"FRC Copilot\" Feature Studio. Remove it by hand.")
            del chosen[name]

    out: dict = {"removed" if not preview else "would_remove": sorted(chosen)}
    if refused:
        out["refused"] = refused
    if preview or not chosen:
        return out

    ids = {f["featureId"] for f in chosen.values()}
    for feature in chosen.values():
        await client.request("DELETE", f"{path}/featureid/{quote(feature['featureId'], safe='')}")
        logger.info("removed feature %s (%s)", feature["featureId"], feature.get("name"))

    # A later feature may have built on what was removed. Read the statuses
    # back only when there is one, since this bucket is ~94/day.
    first = min(i for i, f in enumerate(features) if f.get("featureId") in ids)
    later = [f for f in features[first + 1:] if f.get("featureId") not in ids]
    if later:
        states = ((await client.get(path)).json().get("featureStates") or {})
        affected = {f.get("name"): states.get(f["featureId"], {}).get("featureStatus")
                    for f in later}
        out["later_features"] = affected
        broken = sorted(n for n, s in affected.items() if s == "ERROR")
        if broken:
            out["warning"] = (f"{broken} now regenerate as ERROR: they built on what "
                              f"was removed. Restore it from the document history, or "
                              f"fix those features.")
    out["feature_studios_left"] = sorted(
        {studios[str(f.get("namespace", "")).split("::")[0][1:]] for f in chosen.values()})
    return out


async def remove_instances(client, *, base: str, assembly_id: str, names: list[str],
                           preview: bool = False) -> dict:
    """Remove instances the copilot inserted from one assembly, and re-group."""
    target = f"/assemblies/{base}/e/{assembly_id}"
    definition = (await client.get(target)).json()
    instances = definition.get("rootAssembly", {}).get("instances") or []
    features = (await client.get(f"{target}/features")).json().get("features") or []
    group = next((f for f in features if f.get("featureType") == "mateGroup"
                  and f.get("name") == GROUP_NAME), None)
    members = set(_group_members(group)) if group else set()

    by_name: dict[str, list[dict]] = {}
    for inst in instances:
        by_name.setdefault(str(inst.get("name", "")), []).append(inst)
    chosen, refused = _pick(names, by_name)
    for name, inst in list(chosen.items()):
        if inst.get("id") not in members:
            refused[name] = (f"not placed by the copilot: it is not in the "
                             f"\"{GROUP_NAME}\" group. Remove it by hand.")
            del chosen[name]

    out: dict = {"removed" if not preview else "would_remove": sorted(chosen)}
    if refused:
        out["refused"] = refused
    if preview or not chosen:
        return out

    gone = set()
    for inst in chosen.values():
        await client.request(
            "DELETE", f"{target}/instance/nodeid/{quote(inst['id'], safe='+')}")
        gone.add(inst["id"])
        logger.info("removed instance %s (%s)", inst["id"], inst.get("name"))

    # The group still lists what was removed; rewrite it with what is left.
    left = sorted(members - gone)
    if len(left) >= 2:
        reply = (await client.post(
            f"{target}/features/featureid/{quote(group['featureId'], safe='')}",
            json_body=_group_feature(left, group["featureId"]))).json()
        out["group"] = {"name": GROUP_NAME, "members": len(left),
                        "status": (reply.get("featureState") or {}).get("featureStatus")}
    else:
        out["group"] = {"name": GROUP_NAME, "members": len(left),
                        "status": "left as it was: a group needs two members"}
    return out
