"""The hex spacer's bore arithmetic. Pure: no build123d, no network.

The geometry itself was checked on the solid when the script was written
(2026-12-21: 13.000 mm drawn, 13.000 mm measured across flats); these pin the
numbers a print depends on.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "print_hex_spacer", REPO / "scripts" / "print_hex_spacer.py")
hs = importlib.util.module_from_spec(_spec)
# Registered before exec: @dataclass looks its module up in sys.modules.
sys.modules["print_hex_spacer"] = hs
_spec.loader.exec_module(hs)


def test_half_inch_hex_is_geartrains_constant():
    from src.physics.geartrain import HEX_ACROSS_FLATS_MM
    assert hs.HEX_SIZES_MM["1/2"] == HEX_ACROSS_FLATS_MM == pytest.approx(12.7)
    assert hs.HEX_SIZES_MM["3/8"] == pytest.approx(9.525)


def test_bore_adds_clearance_across_flats():
    bore = hs.bore_for(12.7, 0.3, 25.4)
    assert bore.across_flats == pytest.approx(13.0)
    # across corners = across flats / cos 30
    assert bore.across_corners == pytest.approx(13.0 / math.cos(math.radians(30)))
    assert bore.wall_at_flats == pytest.approx((25.4 - 13.0) / 2)
    assert bore.wall_at_corners < bore.wall_at_flats


def test_one_inch_od_on_half_inch_hex_leaves_about_5mm_at_the_corners():
    # The spacer printed on 2026-12-21: 1/4 in long, 1 in OD, 0.3 mm clearance.
    assert hs.bore_for(12.7, 0.3, 25.4).wall_at_corners == pytest.approx(5.19, abs=0.01)


def test_refuses_a_wall_too_thin_to_print():
    # 1/2 in hex with 0.3 mm clearance is 15.01 mm across corners; a 17 mm OD
    # leaves under 1 mm, less than three perimeters.
    with pytest.raises(ValueError, match="Increase --od"):
        hs.bore_for(12.7, 0.3, 17.0)


def test_refuses_negative_clearance():
    with pytest.raises(ValueError, match="negative"):
        hs.bore_for(12.7, -0.1, 25.4)


def test_clearance_has_no_default(monkeypatch):
    """A printer fit nobody measured must not be baked in (CLAUDE.md), so
    leaving it out is an argparse error before any geometry is built."""
    monkeypatch.setattr("sys.argv", ["print_hex_spacer.py", "--length", "6.35",
                                     "--od", "25.4"])
    with pytest.raises(SystemExit) as exc:
        hs.main()
    assert exc.value.code == 2
