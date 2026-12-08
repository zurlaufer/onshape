"""A tab's own name resolves in the documents robot.toml lists.

Twice a session was refused `where="Intake"` right after `frc_assemble` had
listed a tab called Intake, and the user pasted four URLs (FINDINGS
2026-11-28). These pin that the name now works, that the write boundary does
not move, and that an ambiguous name is refused rather than guessed.
"""

from __future__ import annotations

import pytest

from src.context.tabs import TabIndex
from src.context.workspace import Target, UnknownTarget, Workspace
from src.mcp import server

SCRATCH = "e424515893d4f1ab8b23e5c4"
CITRUS = "8d51b49e4b833c57f7d33bf0"  # a real robot; read-only
W = "65294e9343b8524f94ad5093"
CW = "b6722fcc07bf8d271ff14e47"

INTAKE = "d361c0b1ed991dc8390ccfd3"
ARM_STUDIO = "f0f0f0f0f0f0f0f0f0f0f0f0"


def _workspace() -> Workspace:
    return Workspace([
        Target(document_id=SCRATCH, wvm_id=W, element_id="4fa46792842ff31b21179dad",
               kind="partstudio", name="scratch", writable=True),
        Target(document_id=CITRUS, wvm_id=CW, element_id="57419d060d54790668e1b5ec",
               kind="assembly", name="robot", writable=False),
    ])


class _Elements:
    """GET .../elements per document; counts the reads."""

    def __init__(self, tabs: dict[str, list[dict]]) -> None:
        self.tabs = tabs
        self.reads: list[str] = []

    async def get(self, path, **_):
        did = path.split("/d/")[1].split("/")[0]
        self.reads.append(did)
        listing = self.tabs.get(did, [])
        return type("R", (), {"json": lambda self: listing})()


def _tabs() -> dict[str, list[dict]]:
    return {
        SCRATCH: [
            {"id": INTAKE, "name": "Intake", "elementType": "PARTSTUDIO"},
            {"id": "48844594a8ce8cbe8a0d9fc5", "name": "Drivetrain",
             "elementType": "PARTSTUDIO"},
            {"id": ARM_STUDIO, "name": "FRC Copilot - Intake Arm 2023 [d361c0b1]",
             "elementType": "FEATURESTUDIO"},
            {"id": "07ffbe678eb88a12540692d5", "name": "Robot", "elementType": "ASSEMBLY"},
        ],
        CITRUS: [
            {"id": "a" * 24, "name": "Robot", "elementType": "ASSEMBLY"},
            {"id": "b" * 24, "name": "Climber", "elementType": "PARTSTUDIO"},
        ],
    }


async def test_a_tab_name_resolves_with_its_document_and_kind():
    client = _Elements(_tabs())
    target = await TabIndex(_workspace()).find(client, "intake")
    assert (target.document_id, target.wvm_id, target.element_id) == (SCRATCH, W, INTAKE)
    assert target.kind == "partstudio" and target.writable


async def test_a_tab_in_a_read_only_document_stays_read_only():
    target = await TabIndex(_workspace()).find(_Elements(_tabs()), "Climber")
    assert target.document_id == CITRUS
    assert not target.writable


async def test_two_tabs_with_one_name_are_refused_not_guessed():
    with pytest.raises(UnknownTarget, match="2 tabs are called 'Robot'"):
        await TabIndex(_workspace()).find(_Elements(_tabs()), "Robot")


async def test_the_kind_is_checked():
    with pytest.raises(UnknownTarget, match="needs an assembly"):
        await TabIndex(_workspace()).find(_Elements(_tabs()), "Intake", expect="assembly")


async def test_listings_are_read_once_and_reread_for_a_new_tab():
    client = _Elements(_tabs())
    index = TabIndex(_workspace())
    await index.find(client, "Intake")
    await index.find(client, "Drivetrain")
    assert len(client.reads) == 2  # one per document, then cached
    client.tabs[SCRATCH].append({"id": "c" * 24, "name": "Shooter",
                                 "elementType": "PARTSTUDIO"})
    assert (await index.find(client, "Shooter")).element_id == "c" * 24
    assert len(client.reads) == 4
    assert await index.find(client, "Nowhere") is None


class TestThroughTheServer:
    @pytest.fixture(autouse=True)
    def _swap(self, monkeypatch):
        client = _Elements(_tabs())
        monkeypatch.setattr(server, "_workspace", _workspace())
        monkeypatch.setattr(server, "get_client", lambda: client)
        self.client = client

    async def test_where_accepts_a_tab_name_robot_toml_does_not_list(self):
        target = await server._resolve("Intake", expect="partstudio")
        assert target.element_id == INTAKE

    async def test_robot_toml_names_still_cost_nothing(self):
        assert (await server._resolve("scratch")).name == "scratch"
        assert self.client.reads == []

    async def test_an_unknown_name_says_both_places_were_searched(self):
        with pytest.raises(UnknownTarget) as caught:
            await server._resolve("Intak")
        text = str(caught.value)
        assert "Known names: robot, scratch" in text
        assert "tabs with that in their name: ['FRC Copilot - Intake Arm 2023" in text

    async def test_a_url_is_never_looked_up_as_a_tab_name(self):
        with pytest.raises(UnknownTarget):
            await server._resolve("https://cad.onshape.com/documents/nothing")
        assert self.client.reads == []


class _Studio(_Elements):
    """Adds GET /featurestudios/... returning a module of `lines` lines."""

    def __init__(self, tabs, lines: int) -> None:
        super().__init__(tabs)
        self.module = "\n".join(
            ["FeatureScript 3132;"]
            + [f'    const STOW_{i} = {i} * degree; // "stowed" angle, line {i + 2}'
               for i in range(lines - 1)])

    async def get(self, path, **kw):
        if path.startswith("/featurestudios/"):
            contents = self.module
            return type("R", (), {"json": lambda self: {"contents": contents}})()
        return await super().get(path, **kw)


class TestFeatureStudioSource:
    """2026-11-28: the user had to open the studio and paste 13.5 KB of it."""

    @pytest.fixture(autouse=True)
    def _swap(self, monkeypatch):
        monkeypatch.setattr(server, "_workspace", _workspace())
        self.client = _Studio(_tabs(), lines=400)
        monkeypatch.setattr(server, "get_client", lambda: self.client)

    async def _read(self, path=None):
        import json
        from src.context.queries import MAX_RESPONSE_BYTES
        text = await server.onshape_assembly_overview(
            "FRC Copilot - Intake Arm 2023 [d361c0b1]", path=path)
        assert len(text.encode("utf-8")) <= MAX_RESPONSE_BYTES + 512
        return json.loads(text)

    async def test_a_studio_is_read_by_its_tab_name_in_pages_of_whole_lines(self):
        first = await self._read()
        assert first["source"].startswith("FeatureScript 3132;")
        assert first["total_lines"] == 400
        start, end = map(int, first["lines"].split("-"))
        assert start == 1 and end < 400
        assert first["next"] == f'path="{end + 1}-400"'
        assert "to_change_it" not in first

        rest, pages = [first["source"]], 1
        while "next" in (page := first):
            first = await self._read(page["next"].split('"')[1])
            rest.append(first["source"])
            pages += 1
        assert "\n".join(rest) == self.client.module
        assert "frc_apply_featurescript" in first["to_change_it"]
        assert pages > 1

    async def test_a_bad_range_says_what_path_means_here(self):
        text = await server.onshape_assembly_overview(
            "FRC Copilot - Intake Arm 2023 [d361c0b1]", path="Robot <1>")
        assert "line range" in text
