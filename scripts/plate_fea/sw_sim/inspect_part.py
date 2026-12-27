"""List the solid bodies of a (copied) multibody part: name, material, volume, box.

    python scripts/plate_fea/sw_sim/inspect_part.py C:/path/to/copy.SLDPRT
"""
import sys

from swcom import app, as_sw, open_documents, open_part

SW_SOLID_BODY = 0


def main(path: str) -> None:
    sw = app()
    print("SOLIDWORKS", sw.RevisionNumber(), "open before:", open_documents(sw))
    doc = open_part(sw, path)
    cfg = as_sw(as_sw(doc.ConfigurationManager, "IConfigurationManager").ActiveConfiguration, "IConfiguration").Name
    print("opened", doc.GetTitle(), "config", cfg)
    bodies = [as_sw(b, "IBody2") for b in (as_sw(doc, "IPartDoc").GetBodies2(SW_SOLID_BODY, True) or ())]
    print(len(bodies), "solid bodies")
    for b in bodies:
        mp = b.GetMassProperties(2700.0)  # [cx,cy,cz, vol, area, mass, ...] SI
        box = b.GetBodyBox()              # xmin,ymin,zmin,xmax,ymax,zmax (m)
        dims = sorted(round((box[i + 3] - box[i]) * 1000, 2) for i in range(3))
        mat = b.GetMaterialPropertyName(cfg, "")
        print(f"  {b.Name!r:40} mat={mat!r:22} vol={mp[3]*1e9:10.0f} mm3 "
              f"box={dims} min=({box[0]*1000:.1f},{box[1]*1000:.1f},{box[2]*1000:.1f})")


if __name__ == "__main__":
    main(sys.argv[1])
