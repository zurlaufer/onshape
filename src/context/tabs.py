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

__all__ = ["TabIndex"]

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
