"""Removing what the copilot made, and refusing everything else.

Asked for on 2026-11-28: cleaning up after the copilot was the user's job.
Provenance comes from Onshape (the feature's Feature Studio, the copilot's
group), never from the request, so a student's own work cannot be removed by
a misheard name. Measured the same day: removing an assembly instance is 200
with a Write-scoped key; removing a tab is 403.
"""

from __future__ import annotations

import json

import pytest

from src.context.workspace import Target, Workspace
from src.mcp import server
from src.skills.assemble import GROUP_NAME
from src.skills.remove import remove_features, remove_instances

DOC, W = "e424515893d4f1ab8b23e5c4", "65294e9343b8524f94ad5093"
CITRUS = "8d51b49e4b833c57f7d33bf0"
INTAKE, ROBOT = "d361c0b1ed991dc8390ccfd3", "07ffbe678eb88a12540692d5"
OURS, THEIRS = "aaaaaaaaaaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbbbbbbbbbb"
BASE = f"d/{DOC}/w/{W}"


class _R:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class _Onshape:
    """One Part Studio with three features, one assembly with a group."""

    def __init__(self) -> None:
        self.features = [
            {"featureId": "F1", "name": "Intake Arm 2023", "namespace": f"e{OURS}::m1"},
            {"featureId": "F2", "name": "Sketch 1", "namespace": ""},
            {"featureId": "F3", "name": "Intake Tower Mount", "namespace": f"e{OURS}::m2"},
            {"featureId": "F4", "name": "Student Gusset", "namespace": f"e{THEIRS}::m3"},
        ]
        self.status = {"F1": "OK", "F2": "OK", "F3": "OK", "F4": "OK"}
        self.instances = [{"id": f"I{i}", "name": f"Part {i} <1>"} for i in range(1, 5)]
        self.group = {"featureId": "G1", "featureType": "mateGroup", "name": GROUP_NAME,
                      "parameters": [{"parameterId": "occurrencesQuery", "queries": [
                          {"path": ["I1"]}, {"path": ["I2"]}, {"path": ["I3"]}]}]}
        self.deleted: list[str] = []
        self.posts: list[tuple[str, dict]] = []

    async def get(self, path, **_):
        if path.endswith("/elements"):
            return _R([
                {"id": INTAKE, "name": "Intake", "elementType": "PARTSTUDIO"},
                {"id": ROBOT, "name": "Robot", "elementType": "ASSEMBLY"},
                {"id": OURS, "name": "FRC Copilot - Intake Arm 2023 [d361c0b1]",
                 "elementType": "FEATURESTUDIO"},
                {"id": THEIRS, "name": "Gusset Generator", "elementType": "FEATURESTUDIO"}])
        if path.startswith("/partstudios/") and path.endswith("/features"):
            return _R({"features": self.features,
                       "featureStates": {k: {"featureStatus": v} for k, v in self.status.items()}})
        if path.startswith("/assemblies/") and path.endswith("/features"):
            return _R({"features": [self.group]})
        if path.startswith("/assemblies/"):
            return _R({"rootAssembly": {"instances": self.instances}})
        raise AssertionError(path)

    async def post(self, path, *, json_body=None, **_):
        self.posts.append((path, json_body))
        return _R({"featureState": {"featureStatus": "OK"}})

    async def request(self, method, path, **_):
        assert method == "DELETE"
        fid = path.rsplit("/", 1)[-1]
        self.deleted.append(fid)
        self.features = [f for f in self.features if f["featureId"] != fid]
        self.instances = [i for i in self.instances if i["id"] != fid]
        if fid == "F1":  # the tower mount built on the arm's plates
            self.status["F3"] = "ERROR"
        return _R({})


STUDIOS = {OURS: "FRC Copilot - Intake Arm 2023 [d361c0b1]", THEIRS: "Gusset Generator"}


class TestFeatures:
    async def test_a_copilot_feature_is_removed(self):
        client = _Onshape()
        out = await remove_features(client, base=BASE, part_studio_id=INTAKE,
                                    studios=STUDIOS, names=["Intake Tower Mount"])
        assert out["removed"] == ["Intake Tower Mount"] and client.deleted == ["F3"]
        assert out["feature_studios_left"] == ["FRC Copilot - Intake Arm 2023 [d361c0b1]"]

    async def test_a_students_feature_is_refused_by_name(self):
        client = _Onshape()
        out = await remove_features(client, base=BASE, part_studio_id=INTAKE,
                                    studios=STUDIOS, names=["Student Gusset", "Sketch 1"])
        assert client.deleted == []
        assert set(out["refused"]) == {"Student Gusset", "Sketch 1"}
        assert "not made by the copilot" in out["refused"]["Student Gusset"]

    async def test_preview_removes_nothing(self):
        client = _Onshape()
        out = await remove_features(client, base=BASE, part_studio_id=INTAKE,
                                    studios=STUDIOS, names=["Intake Arm 2023"], preview=True)
        assert out["would_remove"] == ["Intake Arm 2023"] and client.deleted == []

    async def test_a_later_feature_that_now_fails_is_reported(self):
        client = _Onshape()
        out = await remove_features(client, base=BASE, part_studio_id=INTAKE,
                                    studios=STUDIOS, names=["Intake Arm 2023"])
        assert out["later_features"]["Intake Tower Mount"] == "ERROR"
        assert "Intake Tower Mount" in out["warning"]


class TestInstances:
    async def test_a_grouped_instance_is_removed_and_the_group_rewritten(self):
        client = _Onshape()
        out = await remove_instances(client, base=BASE, assembly_id=ROBOT,
                                     names=["Part 2 <1>"])
        assert client.deleted == ["I2"]
        path, body = client.posts[-1]
        assert path.endswith("/features/featureid/G1")
        left = [q["path"][0] for q in body["feature"]["parameters"][0]["queries"]]
        assert left == ["I1", "I3"] and out["group"]["status"] == "OK"

    async def test_an_instance_outside_the_group_is_refused(self):
        client = _Onshape()
        out = await remove_instances(client, base=BASE, assembly_id=ROBOT,
                                     names=["Part 4 <1>", "Nothing <9>"])
        assert client.deleted == [] and client.posts == []
        assert "not placed by the copilot" in out["refused"]["Part 4 <1>"]
        assert out["refused"]["Nothing <9>"] == "no such name here"


class TestTheTool:
    @pytest.fixture(autouse=True)
    def _swap(self, monkeypatch):
        self.client = _Onshape()
        from src.api.write_policy import WritePolicy
        self.client.write_policy = WritePolicy(frozenset({DOC}))
        self.client.quota = type("Q", (), {"requests_used": 0,
                                           "snapshot": staticmethod(lambda: {})})()
        monkeypatch.setattr(server, "_workspace", Workspace([
            Target(document_id=DOC, wvm_id=W, element_id=INTAKE, kind="partstudio",
                   name="intake", writable=True),
            Target(document_id=CITRUS, wvm_id="c" * 24, element_id="d" * 24,
                   kind="assembly", name="robot", writable=False)]))
        monkeypatch.setattr(server, "get_client", lambda: self.client)

    async def test_it_removes_and_says_how_to_restore(self):
        out = json.loads(await server.frc_remove("intake", ["Intake Tower Mount"]))
        assert out["ok"] and out["removed"] == ["Intake Tower Mount"]
        assert "history" in out["history"] and "delete permission" in out["tabs"]

    async def test_the_team_robot_is_refused_before_any_request(self):
        out = json.loads(await server.frc_remove("robot", ["anything"]))
        assert out["stage"] == "write_safety" and self.client.deleted == []

    async def test_a_tab_cannot_be_removed(self):
        out = json.loads(await server.frc_remove(
            f"https://cad.onshape.com/documents/{DOC}/w/{W}/e/{OURS}", ["x"]))
        assert out["ok"] is False and "delete permission" in out["error"]
