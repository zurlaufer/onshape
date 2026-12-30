"""Save one body of a (copied) multibody part as its own part, for Simulation.

Opens the copy, reports the part-level material, keeps only the named body
(Delete/Keep Body, keep), and saves the result under a NEW name next to the
copy. The source copy is closed without saving.

    python scripts/plate_fea/sw_sim/isolate_body.py COPY.SLDPRT BODY_NAME OUT.SLDPRT
"""
import os
import sys

from swcom import app, as_sw, const, open_part

SW_SOLID_BODY = 0


def main(src: str, body_name: str, out: str) -> None:
    out = os.path.abspath(out)
    if os.path.exists(out):
        raise SystemExit(f"refusing to overwrite {out}")
    sw = app()
    doc = open_part(sw, src)
    part = as_sw(doc, "IPartDoc")
    cfg = as_sw(as_sw(doc.ConfigurationManager, "IConfigurationManager").ActiveConfiguration,
                "IConfiguration").Name
    print("part material:", part.GetMaterialPropertyName2(cfg, ""))
    bodies = [as_sw(b, "IBody2") for b in part.GetBodies2(SW_SOLID_BODY, True) or ()]
    target = [b for b in bodies if b.Name == body_name]
    if len(target) != 1:
        raise SystemExit(f"{body_name!r} matched {len(target)} bodies")
    doc.ClearSelection2(True)
    if not target[0].Select2(False, None):
        raise SystemExit("could not select the body")
    fm = as_sw(doc.FeatureManager, "IFeatureManager")
    feat = fm.InsertDeleteBody2(True)  # True: keep the selected body
    if feat is None:
        raise SystemExit("Delete/Keep Body failed")
    doc.ForceRebuild3(False)
    left = part.GetBodies2(SW_SOLID_BODY, True) or ()
    print("bodies left:", [as_sw(b, "IBody2").Name for b in left])
    ext = as_sw(doc.Extension, "IModelDocExtension")
    ok, err, warn = ext.SaveAs3(out.replace("/", "\\"), const.swSaveAsCurrentVersion,
                                const.swSaveAsOptions_Silent | const.swSaveAsOptions_Copy,
                                None, None, 0, 0)
    print("saved copy" if ok else f"SaveAs failed err={err} warn={warn}", out)
    sw.CloseDoc(doc.GetTitle())  # the work copy, unsaved


if __name__ == "__main__":
    main(*sys.argv[1:4])
