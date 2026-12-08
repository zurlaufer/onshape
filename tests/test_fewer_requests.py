"""Option 4 of the API-allocation review (2026-12-09): fewer requests, and
nothing read less often than the data can change.

Each saving here drops a request whose answer was already in hand: a second
read of the same Feature Studio, a second read of the same featurespecs, a
tab list read twice in one write, and Feature Studio reads for features that
cannot carry what the read looks for.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.skills.apply import ensure_feature_studio
from src.skills.templates import TYPES_WITH_DEFAULTS

from tests.test_persist import _FakeOnshape, _Measured, persist

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "src" / "skills" / "templates"


class _Counting(_Measured):
    pass


async def test_a_write_reads_each_thing_once():
    client = _Counting(regen_status="OK")
    assert (await persist(client)).ok
    reads = [p for m, p in client.calls if m == "GET"]
    studio = [p for p in reads if p.startswith("/featurestudios/") and p.endswith("/e/FS")]
    specs = [p for p in reads if p.endswith("/featurespecs")]
    assert len(studio) == 1, studio
    assert len(specs) == 1, specs
    total = len(client.calls)
    assert total == 5, client.calls  # studio, write, specs, features, insert


async def test_the_studio_write_still_carries_the_microversion_it_read():
    """Reusing the read must not change what the write sends."""
    client = _FakeOnshape()
    sent = []
    original_post = client.post

    async def post(path, *, json_body=None, **kw):
        if path.startswith("/featurestudios/") and path.endswith("/e/FS"):
            sent.append(dict(json_body))
        return await original_post(path, json_body=json_body, **kw)

    client.post = post
    await persist(client)
    assert sent[0]["sourceMicroversion"] == "m1"
    assert sent[0]["serializationVersion"] == "1.2.21"


async def test_a_tab_list_in_hand_is_not_read_again():
    class Client:
        calls = 0

        async def get(self, path, **_):
            Client.calls += 1
            raise AssertionError("read again")

    tabs = [{"id": "S1", "name": "FRC Copilot - Plate [ab]", "elementType": "FEATURESTUDIO"}]
    sid = await ensure_feature_studio(Client(), document_id="d", workspace_id="w",
                                      name="FRC Copilot - Plate [ab]", elements=tabs)
    assert sid == "S1" and Client.calls == 0


def test_every_template_with_a_defaults_line_is_listed():
    """The overview opens a Feature Studio only for these types. A template
    that starts writing the line without being listed would lose its
    `generated_with` silently."""
    for source in TEMPLATES_DIR.glob("*.py"):
        text = source.read_text(encoding="utf-8")
        if "// Defaults:" in text:
            for name in re.findall(r"export const (\w+)", text):
                assert name in TYPES_WITH_DEFAULTS, (source.name, name)
