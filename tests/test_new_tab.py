"""A design gets a Part Studio of its own: `frc_apply_featurescript(tab=...)`.

The book stand session twice asked the user to open a tab and paste its URL,
and the trash can was built inside `scratch` beside robot parts, because no
tool could make a tab (FINDINGS 2026-12-03). The creation endpoint is
unmeasured, written while Onshape answered 402; these pin the behaviour
around it, and the first live use confirms the endpoint.
"""

from __future__ import annotations

import json

import pytest

from src.api.write_policy import WritePolicy
from src.context.tabs import part_studio_tab
from src.context.workspace import Target, UnknownTarget, Workspace
from src.mcp import server

DOC, W = "ff482baef3e16b9f12ad9d35", "28a47fd33e215ebe16f1ec94"
BIN = "a4ca7b9b01e4aa24473d84dc"
NEW = "75de8a1fc02ee1b4f557c533"
MODULE = ('FeatureScript 3132;\nimport(path : "onshape/std/geometry.fs", version : "3132.0");\n'
          'annotation { "Feature Type Name" : "Book Stand" }\n'
          'export const bookStand = defineFeature(function(context is Context, id is Id, '
          'definition is map)\n    precondition\n    {\n    }\n    {\n    });\n')


class _R:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class _Doc:
    def __init__(self, tabs=None, reply=None):
        self.tabs = tabs if tabs is not None else [
            {"id": BIN, "name": "Part Studio 1", "elementType": "PARTSTUDIO"}]
        self.reply = reply if reply is not None else {"id": NEW, "name": "Book Stand"}
        self.posts: list[tuple[str, dict]] = []
        self.base_url = "https://cad.onshape.com"
        self.write_policy = WritePolicy(frozenset({DOC}))
        self.quota = type("Q", (), {"requests_used": 0,
                                    "snapshot": staticmethod(lambda: {})})()

    async def get(self, path, **_):
        assert path == f"/documents/d/{DOC}/w/{W}/elements", path
        return _R(self.tabs)

    async def post(self, path, *, json_body=None, **_):
        self.posts.append((path, json_body))
        return _R(self.reply)


DOCUMENT = Target(document_id=DOC, wvm_id=W, element_id=BIN, name="personal",
                  writable=True)


class TestTheTab:
    async def test_a_missing_tab_is_made_in_the_same_document(self):
        client = _Doc()
        target, report, _ = await part_studio_tab(client, DOCUMENT, "Book Stand", create=True)
        assert client.posts == [(f"/partstudios/d/{DOC}/w/{W}", {"name": "Book Stand"})]
        assert (target.document_id, target.element_id, target.kind) == (DOC, NEW, "partstudio")
        assert report == {"name": "Book Stand", "created": True}

    async def test_an_existing_part_studio_is_reused_not_duplicated(self):
        client = _Doc(tabs=[{"id": NEW, "name": "book stand", "elementType": "PARTSTUDIO"}])
        target, report, _ = await part_studio_tab(client, DOCUMENT, "Book Stand", create=True)
        assert client.posts == [] and target.element_id == NEW
        assert report["created"] is False

    async def test_a_preview_never_makes_the_tab(self):
        client = _Doc()
        target, report, _ = await part_studio_tab(client, DOCUMENT, "Book Stand", create=False)
        assert target is None and report["would_create"] and client.posts == []

    async def test_a_same_named_tab_of_another_kind_is_refused(self):
        client = _Doc(tabs=[{"id": NEW, "name": "Book Stand", "elementType": "ASSEMBLY"}])
        with pytest.raises(UnknownTarget, match="not a Part Studio"):
            await part_studio_tab(client, DOCUMENT, "Book Stand", create=True)
        assert client.posts == []

    async def test_two_same_named_tabs_are_refused(self):
        same = {"name": "Book Stand", "elementType": "PARTSTUDIO"}
        client = _Doc(tabs=[{**same, "id": "a" * 24}, {**same, "id": "b" * 24}])
        with pytest.raises(UnknownTarget, match="2 tabs"):
            await part_studio_tab(client, DOCUMENT, "Book Stand", create=True)

    async def test_a_reply_without_an_id_is_reported_not_guessed(self):
        """The endpoint is unmeasured; an unexpected reply must not be used."""
        with pytest.raises(UnknownTarget, match="no id"):
            await part_studio_tab(_Doc(reply={}), DOCUMENT, "Book Stand", create=True)


class TestThroughTheTool:
    @pytest.fixture(autouse=True)
    def _swap(self, monkeypatch):
        self.client = _Doc()
        self.persisted: dict = {}
        monkeypatch.setattr(server, "_workspace", Workspace([DOCUMENT]))
        monkeypatch.setattr(server, "get_client", lambda: self.client)

        async def studio(client, *, document_id, workspace_id, name, elements=None):
            self.persisted["elements_reused"] = elements is not None
            self.persisted["studio_name"] = name
            return "S" * 24

        async def persist(client, module, **kw):
            self.persisted.update(kw)
            from src.skills.apply import PersistResult
            return PersistResult(ok=True, problems=[], feature_id="F1",
                                 feature_type="bookStand", namespace="eS::m1")

        async def compile_only(client, module, **kw):
            return True, []

        monkeypatch.setattr(server, "ensure_feature_studio", studio)
        monkeypatch.setattr(server, "persist_feature", persist)
        monkeypatch.setattr(server, "apply_module", compile_only)

    async def test_the_feature_lands_in_the_new_tab(self):
        out = json.loads(await server.frc_apply_featurescript(
            "personal", MODULE, "Book Stand", tab="Book Stand"))
        assert out["ok"] and out["tab"]["created"] is True
        assert out["tab"]["url"].endswith(f"/e/{NEW}")
        assert self.persisted["part_studio_id"] == NEW
        assert self.persisted["studio_name"].endswith(f"[{NEW[:8]}]")
        assert self.persisted["elements_reused"], "the tab list was read once"

    async def test_a_preview_reports_the_tab_it_would_make(self):
        out = json.loads(await server.frc_apply_featurescript(
            "personal", MODULE, "Book Stand", tab="Book Stand", preview=True))
        assert out["ok"] and out["tab"] == {"name": "Book Stand", "would_create": True}
        assert self.client.posts == []

    async def test_a_document_url_is_enough_with_tab(self):
        out = json.loads(await server.frc_apply_featurescript(
            f"https://cad.onshape.com/documents/{DOC}/w/{W}", MODULE, "Book Stand",
            tab="Book Stand"))
        assert out["ok"] and self.persisted["part_studio_id"] == NEW

    async def test_without_tab_a_document_url_is_still_refused(self):
        answer = await server.frc_apply_featurescript(
            f"https://cad.onshape.com/documents/{DOC}/w/{W}", MODULE, "Book Stand")
        assert "not a tab" in answer and self.client.posts == []
