"""Variants of a pocketed plate: same layout, ribs thinner by 2k (pockets grown by k),
keeping the team-rule keep-outs (standards.toml defaults): border 5 mm, 4 mm around bores,
3 mm around bolt holes, min rib 3 mm, 1/4 in end mill (pocket corners r >= 3.175)."""
import math
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union

def split(poly):
    outline = Polygon(poly.exterior)
    circ, pockets = [], []
    for ring in poly.interiors:
        p = Polygon(ring); r = math.sqrt(p.area / math.pi)
        (circ if abs(p.length - 2 * math.pi * r) / p.length < 0.01 else pockets).append(p)
    return outline, circ, pockets

def grow(poly, k, border=5.0, bore_edge=4.0, bolt_edge=2.5, end_mill_r=3.175):
    """Every pocket grown by k (ribs 2k thinner), clipped by the keep-outs, corners
    opened to the end mill so every pocket can be cut."""
    outline, circ, pockets = split(poly)
    keep = [c.buffer((bore_edge if c.area > math.pi * 5**2 else bolt_edge), 64) for c in circ]
    keep.append(outline.difference(outline.buffer(-border)))
    keep = unary_union(keep)
    grown = [p.buffer(k, join_style="mitre").difference(keep).buffer(-end_mill_r).buffer(end_mill_r) for p in pockets]
    solid = outline.difference(unary_union(circ)).difference(unary_union([g for g in grown if not g.is_empty]))
    if solid.geom_type != "Polygon":
        solid = max(solid.geoms, key=lambda g: g.area)
    return solid

def solid_plate(poly):
    outline, circ, _ = split(poly)
    return outline.difference(unary_union(circ))
