"""Grid search of the block-first rules on one roof, scored against an answer key (30 Nov 2026).

    python -m step03_simulate_generation.calibrate_blocks --lat 41.404361 --lon 2.2 --laz-dir data\\lidar --usable data\\roof\\cep9_yellow_good_usable.geojson --reference data\\roof\\cep9_real_blocks_reference.geojson --photo-count 130 --official-count 108 --real-kwh 73750 --real-blocks 4 --out data\\pv\\calibration\\cep9

The layout never sees the reference: placement (step02_pv_capacity/blocks.py) gets only the LiDAR good zone, the
footprint and the sunlight field. The reference is read here only to SCORE each parameter set:
  IoU of the panels with the reference blocks, panels outside them (centre more than 0.3 m outside), panel count
  against the photo and official counts, kWh a year against the reported figure (estimated from the sunlight
  field; the chosen set is then computed exactly by shade_yield), and the number of blocks.
Writes <out>_grid.csv (every set, best IoU first). Runs on up to 8 CPU cores.
"""
import argparse
import csv
import itertools
import json
import os
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from shapely.geometry import shape
from shapely.ops import unary_union

GRID = {   # the search space of 30 Nov 2026 (Breno's list); metres / m2, the same for every panel size
    "min_area_m2": [20.7, 25.8, 31.0, 41.3],   # = 8, 10, 12, 16 panels of 540 W (2.584 m2 each)
    "min_depth_m": [0.0, 4.5],                 # 1 or 2 East-West pairs deep (a pair is 2.234 m; 2 pairs 4.868 m)
    "min_length_m": [4.5, 6.5, 11.0],          # = 2, 3, 5 panels of 540 W along the row (4.58, 6.88, 11.48 m)
    "walkway_m": [0.6, 1.0],
    "access_path_m": [0.0, 1.0],
    "min_share": [0.70, 0.75, 0.80, 0.85],
    "pair_gap": [0.25, 0.40],
    "edge_tolerance": [0.0, 0.25],
}
MAX_SHADE = 0.4
WORKERS = 8
_CTX = {}


def _set(ctx):
    _CTX.update(ctx)


def build_context(args):
    """Roof, usable area, sunlight field and reference, built ONCE (the LiDAR tiles are large) and sent to the workers."""
    from step01_select_host.find_building import find_building
    from step02_pv_capacity import layout as lo
    from step02_pv_capacity.lidar_roof import read_roof_from_tiles
    from step03_simulate_generation import yield_field
    from step03_simulate_generation.horizon import surface_model
    from step03_simulate_generation.shade_yield import load_usable, panel_heights
    from step03_simulate_generation.weather import load_tmy
    rec, fp = find_building(None, args["lat"], args["lon"])
    lroof = read_roof_from_tiles(fp, args["laz_dir"], refcat=rec.refcat)
    usable = load_usable(args["usable"])
    az = lo.facing_azimuth(fp)
    field = yield_field.build(lroof, usable, surface_model(fp, args["laz_dir"]), load_tmy(args["weather"]), rec.lat,
                              rec.lon, lo.EW_TILT_DEG, [az, (az + 180) % 360], heights=lambda xy: panel_heights(lroof, xy))
    ref = unary_union([shape(f["geometry"]) for f in json.loads(Path(args["reference"]).read_text())["features"]])
    return dict(fp=fp, usable=usable, field=field, ref=ref, module=lo.get_module(args["panel"]), args=args)


def score(params):
    from step02_pv_capacity import blocks as bk
    c = _CTX
    rules = bk.BlockRules(min_area_m2=params["min_area_m2"], min_depth_m=params["min_depth_m"],
                          min_length_m=params["min_length_m"], walkway_m=params["walkway_m"],
                          access_path_m=params["access_path_m"], min_share=params["min_share"], max_shade=MAX_SHADE)
    pl = bk.place_blocks(c["usable"], c["fp"], c["module"], "ew", rules, pair_gap=params["pair_gap"],
                         edge_tolerance=params["edge_tolerance"], values=c["field"])
    lay = bk.to_layout(pl, c["module"])
    a = c["args"]
    if lay.count:
        P = unary_union(lay.panels)
        iou = P.intersection(c["ref"]).area / P.union(c["ref"]).area
        near = c["ref"].buffer(0.3)
        outside = sum(not near.contains(p.centroid) for p in lay.panels)
        cen = lay.centres()
        kwh = sum(float(c["field"].kwh[min(c["field"].kwh, key=lambda k: abs(((k - az) + 180) % 360 - 180))][
            c["field"].tree.query([x, y])[1]]) for (x, y), az in zip(cen, lay.panel_azimuths())) * c["module"].wp / 1000
    else:
        iou, outside, kwh = 0.0, 0, 0.0
    return {**params, "panels": lay.count, "kwp": round(lay.kwp, 2), "blocks": lay.n_blocks, "iou": round(iou, 3),
            "outside": outside, "vs_photo": lay.count - a["photo_count"], "vs_official": lay.count - a["official_count"],
            "kwh_est": round(kwh), "kwh_vs_real": round(kwh / a["real_kwh"] - 1, 3) if a["real_kwh"] else None,
            "blocks_vs_real": lay.n_blocks - a["real_blocks"]}


def main():
    ap = argparse.ArgumentParser(description="Grid search of the block-first rules, scored against a reference")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--laz-dir", required=True)
    ap.add_argument("--usable", required=True)
    ap.add_argument("--reference", required=True, help="answer key: GeoJSON of the real panel blocks (scoring only)")
    ap.add_argument("--panel", default="cep9_540")
    ap.add_argument("--weather", default="data/weather/barcelona_tmy.json")
    ap.add_argument("--photo-count", type=int, default=0)
    ap.add_argument("--official-count", type=int, default=0)
    ap.add_argument("--real-kwh", type=float, default=0)
    ap.add_argument("--real-blocks", type=int, default=0)
    ap.add_argument("--limit", type=int, help="only the first N sets (to time a run)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    args = {k: getattr(a, k) for k in ("lat", "lon", "laz_dir", "usable", "reference", "panel", "weather",
                                         "photo_count", "official_count", "real_kwh", "real_blocks")}
    sets = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())][:a.limit]
    t = time.time()
    ctx = build_context(args)
    with Pool(min(WORKERS, os.cpu_count() or 1), initializer=_set, initargs=(ctx,)) as pool:
        rows = pool.map(score, sets, chunksize=8)
    rows.sort(key=lambda r: (-r["iou"], abs(r["vs_photo"])))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(f"{a.out}_grid.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} sets in {time.time() - t:.0f} s -> {a.out}_grid.csv")
    for r in rows[:10]:
        print(r)


if __name__ == "__main__":
    main()
