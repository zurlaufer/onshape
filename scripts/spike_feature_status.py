"""Two questions, one insert each, in the scratch Part Studio.

1. Can a failed feature's message be read back? Feature B throws a known
   regenError; an evaluate lambda then asks getFeatureError / getFeatureStatus.
   Also: does the POST /features reply itself carry a message?
2. Which call in the robot session's plate search throws inside a feature?
   Feature A tries getProperty(NAME), evBox3d and evBox3d(tight) on every
   solid, names a 2 mm cube with the counts and first errors, and warns.

Both features are deleted at the end, whatever happens.

RESULT, 2026-11-28, scratch Part Studio (8 solids), std 3132. Cost: 1
evaluate (89 left after), no `GET .../features`.

- The POST /features reply carries `featureState` (WARNING for A, ERROR for
  B), but no message. So `persist_feature` no longer re-reads the features
  list to get a status.
- From an evaluate lambda, `getFeatureError(context, makeId(featureId))`
  returned B's message word for word. `getFeatureStatus` gave
  `{ statusEnum : CUSTOM_ERROR , statusMsg : ..., statusType : ERROR }`.
  `persist_feature` now spends one evaluate on a failure to report it.
- Inside feature A, `getProperty(NAME)` threw "Execution error" on 8 of 8
  solids. `evBox3d`, plain and tight, worked on 8 of 8. The same plate
  search ran in a probe, which is why the robot session's Intake Tower Mount
  probed clean and failed as a feature three times.
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import os
os.chdir(Path(__file__).resolve().parent.parent)

from src.api.onshape_client import OnshapeApiClient  # noqa: E402
from src.skills.apply import apply_module, probe_body  # noqa: E402

DID, WID = "e424515893d4f1ab8b23e5c4", "65294e9343b8524f94ad5093"
PART_STUDIO = "4fa46792842ff31b21179dad"   # "scratch"
STUDIO = "ec66031db7115bc25dd64e88"        # "scratch studio"

MODULE = r'''FeatureScript 3132;
import(path : "onshape/std/geometry.fs", version : "3132.0");

annotation { "Feature Type Name" : "Spike name search" }
export const spikeNameSearch = defineFeature(function(context is Context, id is Id, definition is map)
    precondition
    {
    }
    {
        var solids = evaluateQuery(context, qConstructionFilter(qBodyType(qEverything(EntityType.BODY), BodyType.SOLID), ConstructionObject.NO));
        var names = 0;
        var boxes = 0;
        var tight = 0;
        var nameErr = "";
        var boxErr = "";
        var tightErr = "";
        for (var b in solids)
        {
            try
            {
                getProperty(context, { "entity" : b, "propertyType" : PropertyType.NAME });
                names += 1;
            }
            catch (err)
            {
                nameErr = toString(err);
            }
            try
            {
                evBox3d(context, { "topology" : b });
                boxes += 1;
            }
            catch (err)
            {
                boxErr = toString(err);
            }
            try
            {
                evBox3d(context, { "topology" : b, "tight" : true });
                tight += 1;
            }
            catch (err)
            {
                tightErr = toString(err);
            }
        }
        var summary = "solids " ~ size(solids) ~ " names " ~ names ~ " boxes " ~ boxes ~ " tight " ~ tight
            ~ " | name: " ~ nameErr ~ " | box: " ~ boxErr ~ " | tight: " ~ tightErr;
        fCuboid(context, id + "mark", { "corner1" : vector(-1, -1, -20) * millimeter, "corner2" : vector(1, 1, -18) * millimeter });
        setProperty(context, { "entities" : qCreatedBy(id + "mark", EntityType.BODY), "propertyType" : PropertyType.NAME, "value" : "SPIKE " ~ summary });
        reportFeatureWarning(context, id, summary);
    });

annotation { "Feature Type Name" : "Spike regen error" }
export const spikeRegenError = defineFeature(function(context is Context, id is Id, definition is map)
    precondition
    {
    }
    {
        throw regenError("spike: this message should come back");
    });
'''


def lambda_for(fid_a: str, fid_b: str) -> str:
    return f'''function(context is Context, queries)
{{
    var a = makeId("{fid_a}");
    var b = makeId("{fid_b}");
    var out = {{}};
    try {{ out["warningA"] = getFeatureWarning(context, a); }} catch (err) {{ out["warningA"] = "threw " ~ toString(err); }}
    try {{ out["errorB"] = getFeatureError(context, b); }} catch (err) {{ out["errorB"] = "threw " ~ toString(err); }}
    try {{ out["hasErrorB"] = featureHasError(context, b); }} catch (err) {{ out["hasErrorB"] = "threw " ~ toString(err); }}
    try {{ out["statusB"] = toString(getFeatureStatus(context, b)); }} catch (err) {{ out["statusB"] = "threw " ~ toString(err); }}
    return out;
}}'''


def feature(ns: str, ftype: str, name: str) -> dict:
    return {"feature": {"btType": "BTMFeature-134", "namespace": ns, "name": name,
                        "featureType": ftype, "suppressed": False, "parameters": [],
                        "returnAfterSubfeatures": False, "subFeatures": []}}


async def main() -> None:
    client = OnshapeApiClient.from_env()
    base = f"/partstudios/d/{DID}/w/{WID}/e/{PART_STUDIO}"
    made: list[str] = []
    try:
        compiled, problems = await apply_module(client, MODULE, document_id=DID,
                                                workspace_id=WID, feature_studio_id=STUDIO,
                                                restore=False)
        print("compiled", compiled, [p.message for p in problems])
        if not compiled:
            return
        specs = (await client.get(f"/featurestudios/d/{DID}/w/{WID}/e/{STUDIO}/featurespecs")).json()
        by_type = {s["featureType"]: s["namespace"] for s in specs.get("featureSpecs", [])}
        print("specs", by_type)
        replies = {}
        for ftype, name in (("spikeNameSearch", "SPIKE name search"),
                            ("spikeRegenError", "SPIKE regen error")):
            reply = (await client.post(f"{base}/features",
                                       json_body=feature(by_type[ftype], ftype, name))).json()
            fid = reply.get("feature", {}).get("featureId")
            made.append(fid)
            replies[ftype] = reply
            print(ftype, fid, "featureState:", json.dumps(reply.get("featureState")))
            print("  reply keys:", sorted(reply))
        result = await probe_body(client, lambda_for(made[0], made[1]), document_id=DID,
                                  workspace_id=WID, part_studio_id=PART_STUDIO)
        print("evaluate ok", result.ok, json.dumps(result.value, indent=1))
        print("  problems", [p.message for p in result.problems])
        parts = (await client.get(f"/parts/d/{DID}/w/{WID}/e/{PART_STUDIO}")).json()
        print("SPIKE parts:", [p.get("name") for p in parts if str(p.get("name", "")).startswith("SPIKE")])
    finally:
        for fid in reversed(made):
            if fid:
                await client.request("DELETE", f"{base}/features/featureid/{fid}")
                print("deleted", fid)
        print("quota", json.dumps({k: v.get("remaining") for k, v in client.quota.snapshot().items()}))


asyncio.run(main())
