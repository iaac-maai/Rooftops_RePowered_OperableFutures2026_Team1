"""Block-first placement (step02_pv_capacity/blocks.py), offline on made-up roofs (30 Nov 2026)."""
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
from shapely import affinity
from shapely.geometry import box

from step02_pv_capacity import blocks as bk
from step02_pv_capacity import layout as lo

M540 = lo.get_module(540)        # 2.279 x 1.134 m
M420 = lo.get_module(420)        # 1.722 x 1.134 m
D = M540.short_m * math.cos(math.radians(lo.EW_TILT_DEG))   # 1.117 m: one half on the roof
PAIR = 2 * D                                                 # 2.234 m


def _place(usable, rules=bk.BlockRules(), module=M540, kind="ew", footprint=None, **kw):
    fp = footprint if footprint is not None else usable
    pl = bk.place_blocks(usable, fp, module, kind, rules, edge_tolerance=kw.pop("edge_tolerance", 0), **kw)
    return pl, bk.to_layout(pl, module)


def test_no_lone_half_rows_and_never_single_panels():
    # an L-shaped roof with a ragged edge: every East-West unit is a whole pair facing both ways
    roof = box(0, 0, 20, 9).union(box(0, 9, 7.3, 15.5))
    pl, lay = _place(roof)
    assert lay.count and lay.count % 2 == 0
    rows_by_col = Counter((j // 2, i, j % 2) for j, i in lay.cells)
    for (pair, col, half), n in rows_by_col.items():
        assert (pair, col, 1 - half) in rows_by_col                 # the other half of the pair is there too
    az = np.asarray(lay.panel_azimuths())
    assert (az == lay.azimuth_deg).sum() == (az != lay.azimuth_deg).sum()
    assert all(Counter(lay.block_of)[b] >= 2 for b in set(lay.block_of))   # no block of a single panel
    # south rows: whole rows, at least 2 panels per block
    pl, south = _place(roof, kind="south")
    assert south.kind == "south" and all(Counter(south.block_of)[b] >= 2 for b in set(south.block_of))


def test_blocks_share_one_grid():
    # two separate roof areas: both blocks sit on the same lattice (same row lines and column lines)
    roof = box(0, 0, 12, 6).union(box(16, 0.4, 28, 6.4))
    pl, lay = _place(roof, bk.BlockRules(own_offset_gain=None))
    assert lay.n_blocks == 2 and {b["grid"] for b in pl.blocks} == {0}
    g = pl.grids[0]
    lat = pl.lattice
    v0 = {round((b["box"][1] - g.V[0, 0]) / lat.period_v, 6) % 1 for b in pl.blocks}
    u0 = {round((b["box"][0] - g.U[0, 0]) / lat.pitch_u, 6) % 1 for b in pl.blocks}
    assert v0 <= {0.0, 1.0} and u0 <= {0.0, 1.0}                     # every block starts on a lattice line


def test_own_offset_only_when_it_gains_a_full_row_or_column():
    # area a holds exactly 3 pairs (7.502 m) from v = 0, which fixes the shared grid. Area b starts 1.2 m higher with
    # 0.35 m spare: on the shared grid (rows at 2.634 and 5.268 m) it gets 2 pairs; on its own offset (tried every
    # 0.5 m: 1.5 m fits) it gets 3. With gain 1 it takes its own offset; with gain 5 it must stay on the shared grid.
    a = box(0, 0, 12, 3 * PAIR + 2 * 0.40)
    b = box(16, 1.2, 28, 1.2 + 3 * PAIR + 2 * 0.40 + 0.35)
    fp = box(-1, -1, 29, 11)                                 # building axis = x
    pl1, l1 = _place(a.union(b), bk.BlockRules(own_offset_gain=1), footprint=fp)
    pl5, l5 = _place(a.union(b), bk.BlockRules(own_offset_gain=5), footprint=fp)
    assert any(b_["grid"] != 0 for b_ in pl1.blocks) and l1.count > l5.count
    assert all(b_["grid"] == 0 for b_ in pl5.blocks)


def test_block_rules_in_metres_mean_the_same_for_420_and_540():
    # a 6.0 m minimum length: 3 panels of 420 W (3 x 1.722 + 2 x 0.02 = 5.21 m) is too short, 4 (6.95 m) is enough;
    # 2 panels of 540 W (4.58 m) too short, 3 (6.88 m) enough. Both blocks end up at least 6.0 m long.
    rules = bk.BlockRules(min_length_m=6.0)
    for m, n_min in ((M420, 4), (M540, 3)):
        lat = bk.make_lattice("ew", m, lo.EW_TILT_DEG)
        assert bk.cells_needed(lat, m, rules)[1] == n_min
    strip = box(0, 0, 6.5, PAIR + 0.01)         # 6.5 m: holds 3 x 420 W (5.21 m) and 2 x 540 W (4.58 m), not more
    assert _place(strip, rules, M420)[1].count == 0 and _place(strip, rules, M540)[1].count == 0
    wide = box(0, 0, 7.2, PAIR + 0.01)
    for m in (M420, M540):
        lay = _place(wide, rules, m)[1]
        u = [affinity.rotate(p, 0).bounds for p in lay.panels]
        assert lay.count and max(b[2] for b in u) - min(b[0] for b in u) >= 6.0
    # the area rule counts m2 of panel surface: 20 m2 = 8 panels of 540 W (2.58 m2) or 11 of 420 W (1.95 m2)
    area = bk.BlockRules(min_area_m2=20.0)
    assert bk.cells_needed(bk.make_lattice("ew", M540, 10), M540, area)[2] * 2 == 8
    assert bk.cells_needed(bk.make_lattice("ew", M420, 10), M420, area)[2] * 2 == 12   # 6 pairs: 11 rounds up to whole pairs


def test_walkway_keeps_space_around_an_obstacle():
    roof = box(0, 0, 30, 20)
    usable = roof.difference(box(13, 8, 17, 12))              # a 4 x 4 m plant room in the middle
    _, lay0 = _place(usable, bk.BlockRules(), footprint=roof)
    _, lay1 = _place(usable, bk.BlockRules(walkway_m=1.0), footprint=roof)
    room = box(13, 8, 17, 12)
    assert min(p.distance(room) for p in lay1.panels) >= 1.0 - 1e-6
    assert min(p.distance(room) for p in lay0.panels) < 1.0 and lay1.count < lay0.count


def test_target_kwp_stops_at_the_cap():
    roof = box(0, 0, 30, 20)
    _, full = _place(roof)
    pl, capped = _place(roof, target_kwp=10.0)
    assert full.kwp > 10.0 and capped.kwp <= 10.0 + 1e-9
    assert capped.kwp > 10.0 - 2 * M540.wp / 1000 * 3          # within a few pairs of the cap, whole pairs only
    assert capped.count % 2 == 0


def test_the_layout_ignores_the_reference_file():
    # the answer key is for scoring only: no layout module mentions it, and placement takes no reference input
    root = Path(__file__).resolve().parents[1]
    for f in ("step02_pv_capacity/blocks.py", "step02_pv_capacity/layout.py", "step03_simulate_generation/shade_yield.py",
              "step03_simulate_generation/options.py", "step03_simulate_generation/yield_field.py"):
        text = (root / f).read_text(encoding="utf-8")
        assert "real_blocks_reference" not in text and "reference.geojson" not in text, f
    import inspect
    assert "reference" not in inspect.signature(bk.place_blocks).parameters
    from step03_simulate_generation.shade_yield import shade_yield
    assert inspect.signature(shade_yield).parameters["existing_panels"].default is None   # seeding off by default
