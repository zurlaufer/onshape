"""Which deletions does a Write-scoped key get, and through which endpoints?

On the "SPIKE assemble" tab (875cfdc8...), the one holding four collapsed
MK4i copies from the 2026-11-27 placement spike, which was due for deletion:

1. DELETE one assembly instance (a collapsed module copy).
2. DELETE the whole tab.

Each result is read back. Onshape keeps both in the document history.

RESULT, 2026-11-28, with a key holding OAuth2Read + OAuth2Write only:
- DELETE /assemblies/.../instance/nodeid/{id}: 200, and the instance was gone
  on read-back (56 -> 55). So `frc_remove` and frc_assemble's own clean-up
  need no new scope.
- DELETE /elements/...: 403, and the tab stayed. A tab needs OAuth2Delete,
  which this project never grants, so tabs stay a manual job.
- The instance id (`MYgka5dON+bzlXF8v`) is not hex, so the quota ledger
  opened an entry per id until `nodeid` joined `_ID_FOLLOWS`.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if not (ROOT / "src").is_dir():
    ROOT = Path(r"C:/Users/zurla/Desktop/onshape")
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from src.api.onshape_client import OnshapeApiClient  # noqa: E402

DID, WID = "e424515893d4f1ab8b23e5c4", "65294e9343b8524f94ad5093"
TAB = "875cfdc84ef059400d0fe228"  # SPIKE assemble


async def main() -> None:
    client = OnshapeApiClient.from_env()
    elements = (await client.get(f"/documents/d/{DID}/w/{WID}/elements")).json()
    tab = next(e for e in elements if e.get("id") == TAB)
    print("tab:", tab.get("name"), tab.get("elementType"))
    assert tab.get("name") == "SPIKE assemble", "not the tab this spike is for"

    asm = (await client.get(f"/assemblies/d/{DID}/w/{WID}/e/{TAB}")).json()
    instances = asm["rootAssembly"]["instances"]
    modules = [i for i in instances if i.get("type") == "Assembly"]
    print("instances:", len(instances), "of which sub-assemblies:", len(modules))
    victim = modules[0]
    print("deleting instance", victim["id"], victim.get("name"))
    try:
        reply = await client.request(
            "DELETE", f"/assemblies/d/{DID}/w/{WID}/e/{TAB}/instance/nodeid/{victim['id']}")
        print("  instance DELETE ->", reply.status_code, (reply.text or "")[:300])
    except Exception as exc:  # noqa: BLE001
        print("  instance DELETE raised", type(exc).__name__, str(exc)[:400])
    after = (await client.get(f"/assemblies/d/{DID}/w/{WID}/e/{TAB}")).json()
    ids = {i["id"] for i in after["rootAssembly"]["instances"]}
    print("  still there:", victim["id"] in ids, "| instances now", len(ids))
    print("  features:", [(f.get("name"), f.get("featureType")) for f in after.get("rootAssembly", {}).get("features", [])][:5])

    try:
        reply = await client.request("DELETE", f"/elements/d/{DID}/w/{WID}/e/{TAB}")
        print("tab DELETE ->", reply.status_code, (reply.text or "")[:300])
    except Exception as exc:  # noqa: BLE001
        print("tab DELETE raised", type(exc).__name__, str(exc)[:400])
    elements = (await client.get(f"/documents/d/{DID}/w/{WID}/elements")).json()
    print("tab still there:", any(e.get("id") == TAB for e in elements))
    print("quota", json.dumps({k: v.get("remaining") for k, v in client.quota.snapshot().items()}))


asyncio.run(main())
