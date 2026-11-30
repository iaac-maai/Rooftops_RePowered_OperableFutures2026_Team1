"""East-West layout, per-panel azimuths, one-deep rows and per-direction cut-off (offline, made-up roofs)."""
import math
from types import SimpleNamespace

import numpy as np
import pytest
from shapely.geometry import box

from step02_pv_capacity import layout as lo
from step03_simulate_generation import options as op
from step03_simulate_generation.energy import plane_of_array

MOD = lo.get_module(540)                                       # 2.279 x 1.134 m
DEPTH = MOD.short_m * math.cos(math.radians(lo.EW_TILT_DEG))   # 1.117 m on the roof


def test_pairs_touch_at_the_ridge_and_a_gap_follows_every_pair():
    off = lo.ew_row_offsets(DEPTH, 10.0)
    assert off[1] - off[0] == pytest.approx(DEPTH + lo.EW_RIDGE_GAP_M)            # halves of a pair: no gap
    assert lo.EW_RIDGE_GAP_M == 0.0
    assert off[2] - off[1] == pytest.approx(DEPTH + lo.EW_VALLEY_GAP_M)           # maintenance gap after the pair
    assert off[3] - off[2] == pytest.approx(DEPTH)                                # next pair: no gap again
    gaps = np.diff(off) - DEPTH
    assert np.allclose(gaps[1::2], lo.EW_VALLEY_GAP_M) and np.allclose(gaps[0::2], 0.0)


def test_panel_count_on_a_made_up_rectangle_matches_a_hand_count():
    # 4 panels along a row: 4 x 2.279 + 3 x 0.02 = 9.176 m; 2 pairs across: 2 x 2.234 + 0.40 = 4.868 m
    along = 4 * MOD.long_m + 3 * lo.EW_SIDE_GAP_M
    across = 4 * DEPTH + lo.EW_VALLEY_GAP_M
    roof = box(0, 0, along + 0.3, across + 0.3)                # 0.3 m spare: the search moves in 0.25 m steps
    lay = lo.lay_out_ew(roof, roof, module=MOD)
    assert lay.kind == "ew" and lay.count == 16                # hand count: 4 per row x 4 half-rows
    az = np.array(lay.azimuths)
    assert lay.azimuth_deg == pytest.approx(180.0)             # long edge east-west: halves face south and north
    assert sorted(set(np.round(az, 1))) == [0.0, 180.0] and (az == 180.0).sum() == 8
    # south rows with shade gaps fit fewer on the same roof
    assert lo.lay_out(roof, roof, module=MOD).count < lay.count


def test_both_halves_use_their_own_azimuth_in_the_yield():
    weather = SimpleNamespace(dni=np.array([700.0, 700.0]), dhi=np.array([100.0, 100.0]), ghi=np.array([500.0, 500.0]))
    elev, sun_az = np.array([30.0, 30.0]), np.array([100.0, 260.0])                  # morning sun east, afternoon west
    poa = plane_of_array(weather, elev, sun_az, np.ones((2, 2)), np.ones(2), 10.0, [90.0, 270.0])
    assert poa.shape == (2, 2)
    assert poa[0, 0] > poa[1, 0] and poa[1, 1] > poa[0, 1]     # the east half wins in the morning, the west half after
    one = plane_of_array(weather, elev, sun_az, np.ones((2, 2)), np.ones(2), 10.0, 90.0)
    assert np.allclose(one[0], poa[0])                         # a single azimuth still works as before


def test_one_deep_rows_count_as_blocks_only_when_asked():
    cells = [(0, i) for i in range(5)]                          # a single row of 5 good panels
    kwh = np.full(5, 700.0)
    neat = next(o for o in op.OPTIONS if o["id"] == "neat")
    assert op.classify(cells, kwh, neat, MOD.area_m2)[0].sum() == 0
    assert op.classify(cells, kwh, neat, MOD.area_m2, one_deep_min=4)[0].sum() == 5
    assert op.classify(cells[:3], kwh[:3], neat, MOD.area_m2, one_deep_min=4)[0].sum() == 0   # 3 < 4


def test_each_ew_half_is_judged_against_its_own_direction():
    cells = [(j, i) for j in range(2) for i in range(4)]      # one pair, 4 long
    kwh = np.array([760.0] * 4 + [690.0] * 4)                 # the half facing away makes 9% less
    az = [218.5] * 4 + [38.5] * 4
    best = next(o for o in op.OPTIONS if o["id"] == "best")  # 93% cut-off
    assert op.classify(cells, kwh, best, MOD.area_m2)[0].sum() == 0               # one roof-wide p90: weak half
    assert op.classify(cells, kwh, best, MOD.area_m2, azimuths=az)[0].sum() == 8  # per direction: a 2 x 4 block


def test_the_case_file_sets_the_layout_default():
    from step03_simulate_generation.shade_yield import case_layout_defaults
    assert case_layout_defaults("cep9") == {"orient": "eastwest", "one_deep_rows": 4}
    assert case_layout_defaults("a160") == {}


# ---- general packing rules of 30 Nov 2026 -------------------------------------------------------------

def _rows_across(lay):
    """Distinct start positions of the half-rows across the roof (local v = y here: the halves face 180/0)."""
    return sorted({round(p.bounds[1], 3) for p in lay.panels})


def test_ew_pair_has_no_inner_gap_and_the_pair_gap_is_a_parameter():
    assert lo.EW_RIDGE_GAP_M == 0.0 and lo.EW_VALLEY_GAP_M == 0.40 and lo.EW_SIDE_GAP_M == 0.02
    roof = box(0, 0, 2 * MOD.long_m + 0.5, 4 * DEPTH + 0.60 + 0.01)   # 2 pairs with a 0.60 m gap, 1 cm spare
    for gap in (0.40, 0.60):
        lay = lo.lay_out_ew(roof, roof, module=MOD, valley_gap=gap, cross_axis=False)
        v = np.diff(_rows_across(lay))
        assert lay.count == 8                                          # 2 per row x 4 half-rows
        assert v[0] == pytest.approx(DEPTH, abs=1e-3)                  # halves of a pair touch: no inner gap
        assert v[1] == pytest.approx(DEPTH + gap, abs=1e-3)            # the pair gap is the parameter
        assert v[2] == pytest.approx(DEPTH, abs=1e-3)
    # a 0.80 m gap no longer fits two pairs on this roof: 1 whole pair (4 panels) + a lone half-row (2) is left
    wide = lo.lay_out_ew(roof, roof, module=MOD, valley_gap=0.80, cross_axis=False)
    assert wide.count == 6 and lo.whole_pairs(wide.cells) == 2


def test_side_gap_is_a_parameter():
    roof = box(0, 0, 4 * MOD.long_m + 3 * 0.02 + 0.01, 2 * DEPTH + 0.01)   # 4 panels at 2 cm, not at 5 cm
    assert lo.lay_out_ew(roof, roof, module=MOD, cross_axis=False).count == 8
    assert lo.lay_out_ew(roof, roof, module=MOD, side_gap=0.05, cross_axis=False).count == 6


def test_a_column_of_whole_pairs_is_kept_by_the_neat_rule():
    neat = next(o for o in op.OPTIONS if o["id"] == "neat")
    cells = [(j, 0) for j in range(10)]                     # 1 panel along the row x 5 back-to-back pairs
    kwh = np.full(10, 700.0)
    az = [219.0 if j % 2 == 0 else 39.0 for j in range(10)]
    assert op.classify(cells, kwh, neat, MOD.area_m2, azimuths=az)[0].sum() == 10    # East-West: a pair is 2 wide
    assert op.classify(cells, kwh, neat, MOD.area_m2)[0].sum() == 0                  # south rows: still a 1-wide strip
    # a 2 x 10 strip (2 along x 5 pairs) is kept too, and no lone half: rows 1-4 = half, pair, half -> only the pair
    two = [(j, i) for j in range(10) for i in range(2)]
    assert op.classify(two, np.full(20, 700.0), neat, MOD.area_m2,
                       azimuths=[219.0 if j % 2 == 0 else 39.0 for j, _ in two])[0].sum() == 20
    odd = [(j, 0) for j in range(1, 5)]
    keep = op.classify(odd, np.full(4, 700.0), neat, MOD.area_m2, azimuths=[39.0, 219.0, 39.0, 219.0])[0]
    assert keep.sum() == 0                                  # 1 pair (2 panels, 5.2 m2) < the 2 x 2 minimum of 4 panels


def test_with_setback_0_a_panel_can_touch_the_good_zone_edge():
    from step02_pv_capacity.lidar_roof import usable_mask
    roof = np.zeros((20, 20), bool)
    roof[2:18, 2:18] = True
    u = usable_mask(roof, roof.copy(), np.zeros_like(roof), res=0.5)          # defaults: setback 0, clearance 0
    assert u[2, 2] and u[17, 17] and u.sum() == roof.sum()                    # the edge cells are usable
    assert not usable_mask(roof, roof.copy(), np.zeros_like(roof), res=0.5, edge_setback=1.0)[2, 2]
    # and the layout puts a panel flush against the zone's edge
    zone = box(0, 0, 3 * MOD.long_m + 2 * 0.02, 2 * DEPTH)                    # exactly 3 along x 1 pair, no spare
    lay = lo.lay_out_ew(zone, zone, module=MOD, cross_axis=False)
    assert lay.count == 6
    minx, miny, maxx, maxy = np.array([p.bounds for p in lay.panels]).T
    assert minx.min() == pytest.approx(0, abs=1e-6) and maxy.max() == pytest.approx(zone.bounds[3], abs=1e-6)


def test_offset_search_finds_an_extra_row_on_a_made_up_rectangle():
    # Hand count. Main rectangle: 3 panels along (3 x 2.279 + 2 x 0.02 = 6.877 m) x 3 pairs across
    # (3 x 2.234 + 2 x 0.40 = 7.501 m), plus 3 cm spare, starting 0.13 m above a small 0.5 x 0.2 m sliver
    # that sets the bottom of the zone's bounding box. The pairs only fit when the grid starts between
    # 0.13 and 0.16 m: 0.05 m steps find 0.15 (3 pairs x 3 = 18 panels); 0.25 m steps (the old search)
    # only try 0 and 0.25 and lose a half-row.
    w = 3 * MOD.long_m + 2 * 0.02 + 0.03
    h = 3 * 2 * DEPTH + 2 * 0.40 + 0.03
    zone = box(0, 0.13, w, 0.13 + h).union(box(6.0, 0.0, 6.5, 0.2))
    new = lo.lay_out_ew(zone, zone, module=MOD, cross_axis=False)
    old = lo.lay_out_ew(zone, zone, module=MOD, cross_axis=False, shift_step=0.25)
    assert new.count == 18 and lo.whole_pairs(new.cells) == 9
    assert old.count == 15 and lo.whole_pairs(old.cells) == 6               # 2 pairs + 1 half-row per column


def test_cross_axis_keeps_the_axis_with_more_whole_pairs():
    # a strip 2.6 m deep and 12 m long, long edge east-west: along the building axis 1 pair x 5 panels;
    # turned 90 deg, a 2.279 m panel spans the 2.6 m and only 1 panel per half-row fits in 12 m (4 pairs: 8 panels).
    roof = box(0, 0, 12.0, 2.6)
    along = lo.lay_out_ew(roof, roof, module=MOD, cross_axis=False)
    both = lo.lay_out_ew(roof, roof, module=MOD)
    assert along.count == 10 and both.count == 10 and both.azimuth_deg == pytest.approx(180.0)
