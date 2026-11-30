"""Block-first panel placement (30 Nov 2026): find blocks, then fill them.

Real rooftop plants are a few tidy rectangles of panels on one shared grid lined up with the building, with
space kept around skylights and plant rooms. So instead of "fill the usable area, then keep the good panels",
this module:

1. works in the roof's own frame: u along the building's long axis (the longest edge of the footprint's
   minimum rotated rectangle), v across it; the first half of an East-West pair (or a south row) faces -v;
2. lays ONE shared lattice of "units" over the whole roof. A unit is one back-to-back East-West pair (2 panels,
   whole pairs only) or one south-row panel slot (whole rows only). The lattice offset is the one that fits the
   most units (tried every `shift_step` metres along and across);
3. repeatedly takes the largest rectangle of free units that satisfies the block rules and keeps it as a block.
   A rectangle on another offset (tried every `own_offset_step` metres) is only used when it holds at least
   `own_offset_gain` more full rows or columns than the best shared-lattice block on the same spot;
4. after each block, the units within the block's gap (side gap along, pair/row gap across, or the access path
   if larger) are no longer free.

Block rules are in metres or m2 (BlockRules), so they mean the same with any panel size in panels.csv. Sunlight
is judged per BLOCK: the block's mean yield (each panel against the 90th-percentile panel facing the same way)
must reach min_share, and its mean shade loss must stay under max_shade. A block always holds at least 2 panels.

No site settings: the same code and defaults run on every roof. The defaults of the client options live in
step03_simulate_generation/options.py (BLOCK_OPTIONS).
"""
import math
from dataclasses import dataclass, field

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import box

from . import layout as lo

EDGE_BAND_M = 1.0          # non-usable parts more than this inside the roof outline are obstacles (skylights, plant
                           # rooms, stair housings) and get the walkway; parts at the edge (parapets, courtyard walls)
                           # do not. ASSUMPTION
MIN_OBSTACLE_M2 = 1.0      # smaller non-usable specks (LiDAR noise, small vents) get no walkway. ASSUMPTION
OWN_OFFSET_STEP_M = 0.5    # other lattice offsets tried for "own offset" blocks. ASSUMPTION (speed vs. fit)


@dataclass(frozen=True)
class BlockRules:
    """What makes a valid block. Lengths in metres, area in m2 of panel surface (so the same for 420 and 540 W)."""
    min_area_m2: float = 0.0        # panel surface in the block
    min_depth_m: float = 0.0        # across the rows (an East-West pair is 2 x 1.117 = 2.234 m deep)
    min_length_m: float = 0.0       # along the rows
    walkway_m: float = 0.0          # kept free around obstacles (skylights, plant rooms)
    access_path_m: float = 0.0      # kept free around every block (0 = only the normal gaps)
    min_share: float = None         # block mean yield >= this x the roof's 90th-percentile panel (None = no cut)
    max_shade: float = None         # block mean shade loss <= this (None = no limit)
    own_offset_gain: int = 1        # rows or columns a block must gain to leave the shared lattice (None = never)


@dataclass(frozen=True)
class Lattice:
    kind: str            # "ew" (back-to-back pairs) or "south" (rows facing one way, spaced for winter sun)
    long_m: float        # panel length along the row
    half_m: float        # one panel's depth on the roof (short side x cos tilt)
    unit_m: float        # one unit's depth: an EW pair = 2 halves, a south row = 1 panel
    period_v: float      # unit depth + gap across the rows (EW pair gap, or south row pitch)
    pitch_u: float       # panel length + side gap
    panels_per_unit: int

    @property
    def side_gap(self):
        return self.pitch_u - self.long_m

    @property
    def row_gap(self):
        return self.period_v - self.unit_m


def make_lattice(kind, module, tilt_deg, pair_gap=lo.EW_VALLEY_GAP_M, side_gap=None):
    """The unit lattice for a panel module. kind 'ew': units are whole back-to-back pairs with pair_gap after each;
    kind 'south': units are single panels in rows spaced by layout.row_pitch (no shade at 25 deg sun)."""
    half = module.short_m * math.cos(math.radians(tilt_deg))
    if kind == "ew":
        sg = lo.EW_SIDE_GAP_M if side_gap is None else side_gap
        return Lattice("ew", module.long_m, half, 2 * half, 2 * half + pair_gap, module.long_m + sg, 2)
    sg = lo.GAP_M if side_gap is None else side_gap
    return Lattice("south", module.long_m, half, half, lo.row_pitch(tilt_deg, short_m=module.short_m),
                   module.long_m + sg, 1)


def cells_needed(lat, module, rules):
    """(min rows of units, min columns, min units) from the metre rules; never fewer than 2 panels."""
    min_cols = max(1, math.ceil((rules.min_length_m + lat.side_gap) / lat.pitch_u - 1e-9))
    min_rows = max(1, math.ceil((rules.min_depth_m + lat.row_gap) / lat.period_v - 1e-9))
    min_units = max(1, math.ceil(rules.min_area_m2 / (lat.panels_per_unit * module.area_m2) - 1e-9),
                    math.ceil(2 / lat.panels_per_unit))
    return min_rows, min_cols, min_units


@dataclass
class Grid:
    """Units of one lattice offset, in the roof frame: unit (j, i) spans u in [U, U + long], v in [V, V + unit]."""
    du: float
    dv: float
    U: np.ndarray        # (rows, cols) left edges
    V: np.ndarray        # (rows, cols) bottom edges
    fit: np.ndarray      # (rows, cols) bool: inside the usable area, clear of obstacles + walkway
    share: np.ndarray = None   # (rows, cols) unit yield / p90 (1 if no field)
    loss: np.ndarray = None    # (rows, cols) unit shade loss (0 if no field)
    free: np.ndarray = None


def _grid(lat, local, du, dv):
    minx, miny, maxx, maxy = local.bounds
    us = np.arange(minx + du, maxx - lat.long_m + 1e-6, lat.pitch_u)
    vs = np.arange(miny + dv, maxy - lat.unit_m + 1e-6, lat.period_v)
    if not len(us) or not len(vs):
        return None
    V, U = np.meshgrid(vs, us, indexing="ij")
    rects = shapely.box(U.ravel(), V.ravel(), U.ravel() + lat.long_m, V.ravel() + lat.unit_m)
    fit = shapely.contains(local, rects).reshape(U.shape)
    return Grid(du, dv, U, V, fit)


def _best_rect(g, min_rows, min_cols, min_units, rules):
    """Largest all-free rectangle (rows of units x columns) meeting the size rules and the block sunlight rules.
    Each maximal run of free columns for a row range is checked; when its sunlight fails it is trimmed from the
    weaker end. Returns (j0, j1, i0, i1, mean share) or None."""
    free = g.free
    R, C = free.shape
    share_c = np.pad(np.cumsum(np.cumsum(g.share, 0), 1), ((1, 0), (1, 0)))
    loss_c = np.pad(np.cumsum(np.cumsum(g.loss, 0), 1), ((1, 0), (1, 0)))
    total = lambda P, j0, j1, i0, i1: P[j1, i1] - P[j0, i1] - P[j1, i0] + P[j0, i0]
    best, best_key = None, None
    for j0 in range(R):
        run = np.ones(C, bool)
        for j1 in range(j0, R):
            run &= free[j1]
            if not run.any():
                break
            h = j1 - j0 + 1
            if h < min_rows:
                continue
            edges = np.flatnonzero(np.diff(np.concatenate([[0], run.astype(np.int8), [0]])))
            for i0, i1 in zip(edges[0::2], edges[1::2]):
                while i1 - i0 >= min_cols and h * (i1 - i0) >= min_units:
                    n = h * (i1 - i0)
                    if best_key is not None and n < best_key[0]:
                        break
                    s = total(share_c, j0, j1 + 1, i0, i1) / n
                    ok = ((rules.min_share is None or s >= rules.min_share - 1e-9) and
                          (rules.max_shade is None or total(loss_c, j0, j1 + 1, i0, i1) / n <= rules.max_shade + 1e-9))
                    if ok:
                        key = (n, s)
                        if best_key is None or key > best_key:
                            best, best_key = (j0, j1 + 1, i0, i1, s), key
                        break
                    # trim the weaker end column and try again
                    left = total(share_c, j0, j1 + 1, i0, i0 + 1)
                    right = total(share_c, j0, j1 + 1, i1 - 1, i1)
                    if left <= right:
                        i0 += 1
                    else:
                        i1 -= 1
    return best


def _overlap(g, e):
    """Units of grid g overlapping the axis-aligned box e = (u0, v0, u1, v1)."""
    return (g.U < e[2]) & (g.U + _L[0] > e[0]) & (g.V < e[3]) & (g.V + _L[1] > e[1])


_L = [0.0, 0.0]


@dataclass
class Placement:
    """Result in the roof frame: blocks as dicts (grid index, j0, j1, i0, i1, share), plus what is needed to
    turn them into panels."""
    lattice: Lattice
    grids: list
    blocks: list
    rot: float
    centre: tuple
    az: float
    stats: dict = field(default_factory=dict)


def obstacles(usable, footprint, edge_band=EDGE_BAND_M, min_area=MIN_OBSTACLE_M2):
    """Non-usable parts more than edge_band inside the roof outline, larger than min_area: skylights, plant rooms,
    stair housings. Parapets and courtyard walls (at the outline) are not obstacles."""
    inner = footprint.buffer(-edge_band)
    if inner.is_empty:
        return None
    rest = inner.difference(usable) if usable is not None else inner
    parts = [p for p in getattr(rest, "geoms", [rest]) if p.area >= min_area]
    return shapely.union_all(parts) if parts else None


def place_blocks(usable, footprint, module, lattice_kind="ew", rules=BlockRules(), tilt_deg=None, azimuth_deg=None,
                 pair_gap=lo.EW_VALLEY_GAP_M, side_gap=None, edge_tolerance=lo.EDGE_TOLERANCE_M,
                 shift_step=lo.EW_SHIFT_STEP_M, own_offset_step=OWN_OFFSET_STEP_M, values=None, target_kwp=None):
    """Block-first placement on one roof. usable, footprint: shapely polygons in EPSG:25831.
    values(x, y, az) -> (share, loss) arrays: each panel's yield / p90 of its direction and its shade loss
    (step03_simulate_generation.yield_field); None = every panel 1.0 and 0.0 (no sunlight rules).
    target_kwp: keep the sunniest blocks first and stop at this peak power (whole pairs/rows only).
    Returns a Placement; to_layout() turns it into a layout.Layout."""
    tilt = (lo.EW_TILT_DEG if lattice_kind == "ew" else lo.TILT_DEG) if tilt_deg is None else tilt_deg
    lat = make_lattice(lattice_kind, module, tilt, pair_gap, side_gap)
    az = lo.facing_azimuth(footprint) if azimuth_deg is None else azimuth_deg
    centre = (footprint.centroid.x, footprint.centroid.y)
    rot = az - 180.0
    if usable is None or usable.is_empty:
        return Placement(lat, [], [], rot, centre, az, {"candidates": 0})
    zone = lo.with_tolerance(usable, edge_tolerance)
    obs = obstacles(usable, footprint)
    if obs is not None and rules.walkway_m > 0:
        zone = zone.difference(obs.buffer(rules.walkway_m, join_style="mitre"))
    local = affinity.rotate(zone, rot, origin=centre)
    if local.is_empty:
        return Placement(lat, [], [], rot, centre, az, {"candidates": 0})
    shapely.prepare(local)
    # 1. the shared lattice: the offset that fits the most units
    best = None
    for du in np.arange(0, lat.pitch_u, shift_step):
        for dv in np.arange(0, lat.period_v, shift_step):
            g = _grid(lat, local, du, dv)
            if g is not None and (best is None or g.fit.sum() > best.fit.sum()):
                best = g
    if best is None:
        return Placement(lat, [], [], rot, centre, az, {"candidates": 0})
    grids = [best]
    if rules.own_offset_gain is not None:
        for du in np.arange(0, lat.pitch_u, own_offset_step):
            for dv in np.arange(0, lat.period_v, own_offset_step):
                if abs(du - best.du) < 1e-6 and abs(dv - best.dv) < 1e-6:
                    continue
                g = _grid(lat, local, du, dv)
                if g is not None and g.fit.any():
                    grids.append(g)
    for g in grids:
        g.share, g.loss = _unit_values(g, lat, rot, centre, az, values)
        g.free = g.fit.copy()
    min_rows, min_cols, min_units = cells_needed(lat, module, rules)
    _L[:] = [lat.long_m, lat.unit_m]
    gap_u = max(lat.side_gap, rules.access_path_m) - 1e-6
    gap_v = max(lat.row_gap, rules.access_path_m) - 1e-6
    blocks = []
    while True:
        cand = _best_rect(grids[0], min_rows, min_cols, min_units, rules)
        pick = (0, cand) if cand else None
        if rules.own_offset_gain is not None:
            for k, g in enumerate(grids[1:], 1):
                c = _best_rect(g, min_rows, min_cols, min_units, rules)
                if not c or (pick and _units(c) <= _units(pick[1])):
                    continue
                # the best shared-lattice block on the same spot
                e = _extent(g, c)
                shared = grids[0]
                saved = shared.free
                shared.free = saved & _overlap(shared, e)
                local_best = _best_rect(shared, min_rows, min_cols, min_units, rules)
                shared.free = saved
                gain_rows = (c[1] - c[0]) - (local_best[1] - local_best[0] if local_best else 0)
                gain_cols = (c[3] - c[2]) - (local_best[3] - local_best[2] if local_best else 0)
                if local_best is None or max(gain_rows, gain_cols) >= rules.own_offset_gain:
                    pick = (k, c)
        if pick is None:
            break
        k, c = pick
        e = _extent(grids[k], c)
        blocks.append({"grid": k, "j0": c[0], "j1": c[1], "i0": c[2], "i1": c[3], "share": float(c[4]),
                       "units": _units(c), "box": e})
        grown = (e[0] - gap_u, e[1] - gap_v, e[2] + gap_u, e[3] + gap_v)
        for g in grids:
            g.free &= ~_overlap(g, grown)
    pl = Placement(lat, grids, blocks, rot, centre, az, {})
    if target_kwp is not None:
        cap_blocks(pl, module, target_kwp, min_rows, min_cols, min_units)
    # for the "how this layout was made" funnel: the shared lattice's units that fit, and why the unplaced ones went
    g0 = grids[0]
    covered = np.zeros(g0.fit.shape, bool)
    for b in pl.blocks:
        covered |= _overlap(g0, _extent(grids[b["grid"]], (b["j0"], b["j1"], b["i0"], b["i1"])))
    rest = g0.fit & ~covered
    weak = rest & (((g0.share < rules.min_share) if rules.min_share is not None else False) |
                   ((g0.loss > rules.max_shade) if rules.max_shade is not None else False))
    ppu = lat.panels_per_unit
    pl.stats = {"candidates": int(g0.fit.sum()) * ppu, "weak": int(np.sum(weak)) * ppu,
                "loose": int(np.sum(rest & ~weak)) * ppu, "blocks": len(pl.blocks)}
    return pl


def _units(c):
    return (c[1] - c[0]) * (c[3] - c[2])


def _extent(g, c):
    j0, j1, i0, i1 = c[:4]
    return (float(g.U[j0, i0]), float(g.V[j0, i0]), float(g.U[j0, i1 - 1] + _L[0]), float(g.V[j1 - 1, i0] + _L[1]))


def _panel_centres(g, lat, rot, centre):
    """Map coordinates of the centre of every panel of every unit: list of (x, y, which half) arrays."""
    halves = range(2) if lat.kind == "ew" else range(1)
    out = []
    th = math.radians(-rot)
    cx, cy = centre
    for h in halves:
        u = g.U + lat.long_m / 2
        v = g.V + lat.half_m * (h + 0.5)
        x = cx + (u - cx) * math.cos(th) - (v - cy) * math.sin(th)
        y = cy + (u - cx) * math.sin(th) + (v - cy) * math.cos(th)
        out.append((x, y, h))
    return out


def _unit_values(g, lat, rot, centre, az, values):
    if values is None:
        return np.ones(g.U.shape), np.zeros(g.U.shape)
    share = np.zeros(g.U.shape)
    loss = np.zeros(g.U.shape)
    parts = _panel_centres(g, lat, rot, centre)
    for x, y, h in parts:
        a = az if h == 0 else (az + 180.0) % 360
        s, l_ = values(x.ravel(), y.ravel(), a)
        share += s.reshape(g.U.shape)
        loss += l_.reshape(g.U.shape)
    return share / len(parts), loss / len(parts)


def cap_blocks(pl, module, target_kwp, min_rows=1, min_cols=1, min_units=1):
    """Keep the sunniest blocks first and stop at target_kwp. A block that would pass the target is shortened by
    whole columns (then whole rows) while it still meets the block rules; otherwise it is skipped."""
    per_unit_kw = pl.lattice.panels_per_unit * module.wp / 1000
    left = target_kwp + 1e-9
    kept = []
    for b in sorted(pl.blocks, key=lambda b: (-b["share"], -b["units"])):
        rows, cols = b["j1"] - b["j0"], b["i1"] - b["i0"]
        if rows * cols * per_unit_kw <= left:
            kept.append(b)
            left -= rows * cols * per_unit_kw
            continue
        fit_cols = int(left // (rows * per_unit_kw))
        if fit_cols >= min_cols and rows * fit_cols >= min_units:
            kept.append({**b, "i1": b["i0"] + fit_cols, "units": rows * fit_cols})
            left -= rows * fit_cols * per_unit_kw
            continue
        fit_rows = int(left // (cols * per_unit_kw))
        if fit_rows >= min_rows and fit_rows * cols >= min_units:
            kept.append({**b, "j1": b["j0"] + fit_rows, "units": fit_rows * cols})
            left -= fit_rows * cols * per_unit_kw
    pl.blocks = kept
    return pl


def to_layout(pl, module, tilt_deg=None):
    """A layout.Layout of the placed panels: per-panel azimuths (EW halves face az and az + 180), cells on the
    shared lattice (EW: 2 half-rows per unit row), and block_of = the block number of every panel."""
    lat = pl.lattice
    tilt = (lo.EW_TILT_DEG if lat.kind == "ew" else lo.TILT_DEG) if tilt_deg is None else tilt_deg
    panels, cells, azs, block_of = [], [], [], []
    # own-offset blocks get row numbers after the shared lattice's, so no block ever joins two grids
    base = (pl.grids[0].U.shape[0] + 2) * lat.panels_per_unit if pl.grids else 0
    for n, b in enumerate(pl.blocks):
        g = pl.grids[b["grid"]]
        row0 = 0 if b["grid"] == 0 else base
        for j in range(b["j0"], b["j1"]):
            for i in range(b["i0"], b["i1"]):
                u, v = float(g.U[j, i]), float(g.V[j, i])
                for h in range(lat.panels_per_unit):
                    p = box(u, v + h * lat.half_m, u + lat.long_m, v + (h + 1) * lat.half_m)
                    panels.append(affinity.rotate(p, -pl.rot, origin=pl.centre))
                    cells.append((row0 + j * lat.panels_per_unit + h, i))
                    azs.append(pl.az if h == 0 else (pl.az + 180.0) % 360)
                    block_of.append(n)
        if b["grid"] != 0:
            base += (b["j1"] + 2) * lat.panels_per_unit
    kind = "ew" if lat.kind == "ew" else "south"
    lay = lo.Layout(panels, pl.az, tilt, module, cells, azimuths=azs if kind == "ew" else None, kind=kind)
    lay.block_of = block_of
    lay.n_blocks = len(pl.blocks)
    return lay
