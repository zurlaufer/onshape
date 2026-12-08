"""Resolve a tab's own name ("Intake") in the documents robot.toml lists.

WHY THIS EXISTS. `frc_assemble` lists a document's tabs by name, and a
session then asked `onshape_assembly_overview(where="Intake")`, which only
knew robot.toml names and refused: "Cannot resolve 'Intake'". That happened
in both robot sessions (2026-11-27 00:22 and 08:58), and both times the user
had to open four tabs and paste their URLs. The tab names were already on
screen; the tools just did not accept them.

Only documents robot.toml lists are searched, so a name never reaches a
stranger's document, and writability still comes from robot.toml alone: a
tab found here is writable exactly when its document is.

Cost: one `GET .../elements` per listed document, from a ~9000/day bucket,
on the first name robot.toml does not know. Kept for the server's lifetime
and re-read once when a name is missing, so a tab made since then is found.

No `print()` — stdout is the MCP protocol channel.
"""

from __future__ import annotations

import logging
from typing import Any

from .workspace import Target, UnknownTarget, Workspace, check_kind

logger = logging.getLogger(__name__)

__all__ = ["TabIndex", "part_studio_tab"]

#: Onshape's elementType, as the `kind` our tools check.
_KINDS = {"PARTSTUDIO": "partstudio", "ASSEMBLY": "assembly",
          "FEATURESTUDIO": "featurestudio"}


class TabIndex:
    """Tab names of the documents a workspace lists, read on demand."""

    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace
        # One workspace per document. Several manifest entries usually share
        # a document; any of them gives the workspace to list.
        self._documents: dict[str, Target] = {}
        for target in workspace.targets:
            self._documents.setdefault(target.document_id, target)
        self._tabs: dict[str, list[dict[str, Any]]] = {}

    async def _load(self, client, *, refresh: bool) -> int:
        requests = 0
        for did, doc in self._documents.items():
            if did in self._tabs and not refresh:
                continue
            try:
                elements = (await client.get(
                    f"/documents/d/{did}/{doc.wvm}/{doc.wvm_id}/elements")).json()
            except Exception:  # noqa: BLE001 - one unreadable document is not fatal
                logger.exception("could not list the tabs of %s", did)
                elements = []
            self._tabs[did] = [e for e in elements or [] if isinstance(e, dict)]
            requests += 1
        return requests

    def _matches(self, name: str) -> list[Target]:
        wanted = name.strip().lower()
        found = []
        for did, tabs in self._tabs.items():
            doc = self._documents[did]
            for tab in tabs:
                if str(tab.get("name", "")).strip().lower() == wanted:
                    found.append(Target(
                        document_id=did, wvm_id=doc.wvm_id, wvm=doc.wvm,
                        element_id=tab.get("id"),
                        kind=_KINDS.get(str(tab.get("elementType", ""))),
                        name=tab.get("name"),
                        writable=did in self.workspace.writable_documents))
        return found

    def near(self, name: str, limit: int = 8) -> list[str]:
        """Tab names containing `name`, for the refusal message."""
        wanted = name.strip().lower()
        return sorted({str(t.get("name")) for tabs in self._tabs.values()
                       for t in tabs if wanted and wanted in str(t.get("name", "")).lower()
                       })[:limit]

    async def find(self, client, name: str, *, expect: str | None = None) -> Target | None:
        """The one tab called `name`, or None if no listed document has one.

        Raises UnknownTarget when two tabs share the name: guessing between a
        team's tabs is how the wrong part gets written.
        """
        await self._load(client, refresh=False)
        found = self._matches(name)
        if not found:
            await self._load(client, refresh=True)
            found = self._matches(name)
        if not found:
            return None
        if len(found) > 1:
            places = ", ".join(f"{t.kind or 'tab'} in document {t.document_id[:8]}"
                               for t in found)
            raise UnknownTarget(
                f"{len(found)} tabs are called {name!r} ({places}). Paste the "
                f"URL of the one you mean.")
        return check_kind(found[0], expect)


async def part_studio_tab(client, document: Target, name: str, *,
                          create: bool) -> tuple[Target | None, dict, list]:
    """The Part Studio tab called `name` in `document`, made if it is missing.

    WHY. Sessions had no way to start a design in a tab of its own: the book
    stand session twice asked the user to open a Part Studio and paste its URL,
    and the trash can was built 300 mm up inside `scratch`, beside robot parts
    (FINDINGS 2026-12-03). `frc_assemble` already makes its own "Robot" tab.

    An existing Part Studio of that name is reused, so re-running a design
    updates it rather than making "Book Stand 2". A tab of that name that is
    not a Part Studio, or two of them, is refused rather than guessed at.

    UNMEASURED: `POST /partstudios/d/{did}/w/{wid}` with `{"name"}` mirrors
    the assembly endpoint measured on 2026-11-27, and was written while every
    request returned 402 (FINDINGS 2026-12-03). The first live use confirms
    it; a reply without an `id` is reported, not guessed.

    Returns (target, report, tabs read). With `create=False` and no such tab,
    the target is None and the report says the tab would be made. The tab
    list is handed back so the write does not read it a second time.
    """
    base = f"d/{document.document_id}/w/{document.wvm_id}"
    elements = (await client.get(f"/documents/{base}/elements")).json() or []
    wanted = name.strip().lower()
    same = [e for e in elements
            if isinstance(e, dict) and str(e.get("name", "")).strip().lower() == wanted]
    if len(same) > 1:
        raise UnknownTarget(
            f"{len(same)} tabs in this document are called {name!r}. Pass the URL "
            f"of the one you mean as `where`, without `tab`.")
    if same:
        tab = same[0]
        if tab.get("elementType") != "PARTSTUDIO":
            raise UnknownTarget(
                f"This document already has a tab called {name!r}, but it is a "
                f"{str(tab.get('elementType', 'tab')).lower()}, not a Part Studio. "
                f"Choose another name.")
        element_id, created = tab.get("id"), False
    elif not create:
        return None, {"name": name.strip(), "would_create": True}, elements
    else:
        reply = (await client.post(f"/partstudios/{base}",
                                   json_body={"name": name.strip()})).json() or {}
        element_id, created = reply.get("id"), True
        if not element_id:
            raise UnknownTarget(
                f"Onshape created no Part Studio tab called {name!r} (its reply "
                f"carried no id). Open one by hand and pass its URL as `where`.")
        logger.info("made Part Studio tab %r (%s)", name, element_id)
    target = Target(document_id=document.document_id, wvm_id=document.wvm_id,
                    wvm=document.wvm, element_id=element_id, kind="partstudio",
                    name=name.strip(), writable=document.writable)
    return target, {"name": name.strip(), "created": created}, elements
