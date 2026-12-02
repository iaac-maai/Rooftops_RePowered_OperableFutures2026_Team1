"""Step 07c: option B on the legal route, with FIXED shares, for step 08's ROI.

    python -m step07_share_energy.fixed_shares --host-dir data\\host\\cep9 ^
        --neighbours-dir data\\neighbours\\cep9 --prices-dir data\\prices ^
        --shares host=0.30,maria_espinalt=0.13,can_felipa=0.13,bombers_llevant=0.14,homes_30=0.30 ^
        --shares-source "CEP9, email from Cesar Ochoa, 27 Nov 2026" --out data\\sharing\\cep9_fixed

Why this exists. On the legal route (RD 244/2019 collective self-consumption) every member gets
a FIXED share of each hour's output. The battery agent (battery_agent.py) instead decides every
hour who gets the solar, as if the buildings were wired together. Step 08's roi.py therefore
refuses a legal-route ROI built on the battery agent's file. This step writes the same kind of
file from fixed shares, so options A, B, C and "CEP9 real terms" all rest on one energy rule:

  A    host share 1.0, no battery            (step 04 host_table.csv)
  C    host share 1.0, battery at the host   (step 06 battery_sizing.json)
  B    the agreed shares, guests pay --guest-price x PVPC       (this file)
  REF  the agreed shares, guests pay nothing                    (step 07 agreed_shares.py)

There is no B+C on the legal route (team decision, 2 Dec 2026: the research showed it does not
work well). On the wired route roi.py keeps the battery agent's B and B+C.

THE RULE, every hour h and member i (the host is member 0):
    allocated[i,h] = share[i] x G[h]
    used[i,h]      = min(allocated[i,h], D[i,h])
    excess[i,h]    = allocated[i,h] - used[i,h]           goes to the grid
Checks: shares >= 0 and add up to 1; used + excess = G in every hour.

THE OWNER'S MONEY (the owner is the host):
  own use       = host used kWh x PVPC of that hour
  guest sales   = --guest-price x guest used kWh x PVPC  (default 0.9: guests pay PVPC - 10%,
                  the same team choice as the battery agent)
  grid income   = only the HOST's excess, under step 08's monthly cap on the host's bill.
                  ASSUMPTION: a guest's excess is compensated on that guest's own bill, not the
                  owner's (as REF and research_fixed_comparison.py already assume).

allocation_method in the output is "verified_fixed_coefficients" only when --shares-source
names where the shares come from; otherwise "fixed_coefficients_unsourced", which roi.py
refuses on the legal route. "Verified" means the coefficients are sourced and fixed every hour;
the energy itself is still modelled.

Writes fixed_share_summary.json in --out.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from step04_read_host_demand.host_table import read_host_table
from step05_forecast_demand.baseline_profiles import local_hours
from step06_prices_and_battery.prices import read_solar_year_prices
from step07_share_energy.agreed_shares import parse_shares
from step07_share_energy.allocation import account, check
from step07_share_energy.battery_agent import GUEST_DISCOUNT, PRICE_YEARS
from step07_share_energy.candidates import read_demand

VERIFIED = "verified_fixed_coefficients"
UNSOURCED = "fixed_coefficients_unsourced"


def flows(gen, demands, shares):
    """Fixed shares -> (allocated, used, excess), each [members, hours]. Raises on bad shares."""
    gen = np.asarray(gen, dtype=float)
    demands = np.asarray(demands, dtype=float)
    shares = np.asarray(shares, dtype=float)
    if shares.ndim != 1 or demands.shape != (len(shares), len(gen)):
        raise ValueError("one share per member, and one demand row per member over the same hours")
    if not np.isfinite(shares).all() or (shares < 0).any() or not np.isclose(shares.sum(), 1.0, atol=1e-9):
        raise ValueError(f"shares must be at least 0 and add up to 1 (they add up to {shares.sum():.6f})")
    beta = np.repeat(shares[:, None], len(gen), axis=1)
    check(beta, gen)
    allocated, used, excess = account(beta, gen, demands)
    if not np.allclose(used.sum(0) + excess.sum(0), gen, atol=1e-6, rtol=0):
        raise AssertionError("hourly generation not conserved")
    return allocated, used, excess


def money(gen, demands, shares, pvpc, spot, months, guest_price, ids):
    """One price year -> a row in the same layout as the battery agent's "without_battery"
    (what roi.py reads), plus the kWh of each member."""
    pvpc, spot = np.asarray(pvpc, dtype=float), np.asarray(spot, dtype=float)
    months = np.asarray(months)
    allocated, used, excess = flows(gen, demands, shares)
    host_grid = np.asarray(demands, dtype=float)[0] - used[0]
    monthly = {"export_kwh": [], "export_spot_eur": [], "host_grid_kwh": [], "host_grid_eur": []}
    for m in range(1, 13):
        k = months == m
        monthly["export_kwh"].append(round(float(excess[0][k].sum()), 3))
        monthly["export_spot_eur"].append(round(float((excess[0][k] * spot[k]).sum()), 3))
        monthly["host_grid_kwh"].append(round(float(host_grid[k].sum()), 3))
        monthly["host_grid_eur"].append(round(float((host_grid[k] * pvpc[k]).sum()), 3))
    host_saving = float((used[0] * pvpc).sum())
    sales = float(guest_price * (used[1:] * pvpc).sum())
    total = float(np.sum(gen))
    return {"monthly": monthly, "battery_kwh": 0.0, "cycles_per_year": 0.0,
            "generated_kwh": round(total), "used_by_buildings_kwh": round(float(used.sum())),
            "used_share": round(float(used.sum()) / total, 3) if total else 0.0,
            "host_excess_kwh": round(float(excess[0].sum())),
            "guests_excess_kwh": round(float(excess[1:].sum())),
            "owner_host_saving_eur": round(host_saving, 2), "owner_sales_to_guests_eur": round(sales, 2),
            "per_building": {i: {"share": round(float(shares[k]), 4), "allocated_kwh": round(float(allocated[k].sum())),
                                 "used_kwh": round(float(used[k].sum())), "excess_kwh": round(float(excess[k].sum()))}
                             for k, i in enumerate(ids)}}


def run(gen, ids, demands, shares, sy, months, guest_price, shares_source=""):
    """-> the fixed_share_summary.json dict, for every price year step 06 saved."""
    if not 0 <= guest_price <= 1:
        raise ValueError("guest price must be between 0 (free) and 1 (full grid price)")
    years = {}
    for y in PRICE_YEARS:
        row = money(gen, demands, shares, sy["pvpc"][y], sy["spot"][y], months, guest_price, ids)
        years[str(y)] = {"without_battery": row}
    source = (shares_source or "").strip()
    return {"allocation_method": VERIFIED if source else UNSOURCED, "shares_source": source,
            "shares": {i: float(s) for i, s in zip(ids, shares)}, "buildings": list(ids),
            "guest_price_share_of_grid": guest_price, "guest_discount": round(1.0 - guest_price, 6),
            "battery_kwh": 0.0, "sizing_with_guests": [], "price_years": years,
            "note": "Fixed shares every hour; no battery (no B+C on the legal route). "
                    "A guest's unused share is credited on its own bill, not the owner's (ASSUMPTION)."}


def main():
    ap = argparse.ArgumentParser(description="Step 07c: option B with fixed shares (legal route), for step 08")
    ap.add_argument("--host-dir", required=True, help="step 04's output folder")
    ap.add_argument("--neighbours-dir", required=True, help="step 07 candidates' output folder")
    ap.add_argument("--prices-dir", default="data/prices")
    ap.add_argument("--shares", required=True, help="building_id=share pairs; members not listed split the rest")
    ap.add_argument("--shares-source", default="", help="where the shares come from (needed for the legal ROI)")
    ap.add_argument("--guest-price", type=float, default=1.0 - GUEST_DISCOUNT,
                    help="share of the grid price guests pay (default 0.9; 0 = free, as CEP9 really does)")
    ap.add_argument("--out", default="data/sharing/fixed")
    args = ap.parse_args()
    host = read_host_table(args.host_dir)
    others = read_demand(Path(args.neighbours_dir) / "demand_hourly.csv")
    ids = ["host"] + list(others)
    demands = np.vstack([host["host_demand_kwh"]] + [others[i] for i in others])
    shares = parse_shares(args.shares, ids)
    sy = read_solar_year_prices(Path(args.prices_dir) / "prices_hourly_solar_year.csv")
    _, _, months = local_hours(host["times"])
    res = run(host["generation_kwh"], ids, demands, shares, sy, months, args.guest_price, args.shares_source)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "fixed_share_summary.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    t = res["price_years"]["typical"]["without_battery"]
    print(f"Fixed shares ({res['allocation_method']}): {t['used_share']:.0%} of the solar used; "
          f"host excess {t['host_excess_kwh']:,} kWh, guests' excess {t['guests_excess_kwh']:,} kWh")
    print(f"  owner, typical-year prices: own use EUR {t['owner_host_saving_eur']:,.0f}, "
          f"guest sales EUR {t['owner_sales_to_guests_eur']:,.0f}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
