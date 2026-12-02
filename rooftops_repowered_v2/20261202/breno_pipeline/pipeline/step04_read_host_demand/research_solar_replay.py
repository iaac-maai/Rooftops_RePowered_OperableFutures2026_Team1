"""Explicit, hypothetical year replay for an isolated A160 integration test.

No measurement or installed system is represented. The original source is kept.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from step04_read_host_demand.host_table import read_hourly
from step05_forecast_demand import demand_dataset

SOURCE = Path('data/pv/a160_blocks_hourly_540_neat.csv')
DATASET = Path('examples/pseudo_demand_bcn_2025/a160_hourly_demand_scenarios.csv')
DEST = Path('data/research/a160_2025_replay')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    times, generation = read_hourly(SOURCE)
    if len(times) != 8760 or not np.isfinite(generation).all() or (generation < 0).any():
        raise SystemExit('Expected 8760 nonnegative finite solar values')
    if len(np.unique(times)) != len(times) or not np.all(np.diff(times) == np.timedelta64(60, 'm')):
        raise SystemExit('Solar timestamps must be unique and continuous')
    if not all(str(t).startswith('2023-') and str(t).endswith(':30') for t in times):
        raise SystemExit('Expected the documented 2023 solar sample at minute 30')
    demand = demand_dataset.load(DATASET)[('A160', 'base')]
    if demand_dataset.errors(demand) or demand.time_kind != 'utc' or len(demand.times) != 8760:
        raise SystemExit('Expected a complete verified-format A160 base profile')
    targets = demand.times + np.timedelta64(30, 'm')
    source_by_key = {str(t)[5:]: float(value) for t, value in zip(times, generation)}
    values = np.array([source_by_key[str(t)[5:]] for t in targets])
    if not np.isclose(values.sum(), generation.sum(), rtol=0, atol=1e-6):
        raise SystemExit('Replay must preserve annual generation')
    DEST.mkdir(parents=True, exist_ok=True)
    out = DEST / 'hypothetical_solar_2025_replay.csv'
    with out.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['time_utc', 'kwh'])
        writer.writerows((str(t), f'{v:.8f}') for t, v in zip(targets, values))
    meta = {
        'case': 'A160 only; not CEP9', 'research_only': True, 'hypothetical': True,
        'energy_sharing_eligible': False, 'source_solar': str(SOURCE), 'source_sha256': sha(SOURCE),
        'demand_dataset': str(DATASET), 'demand_sha256': sha(DATASET), 'output_sha256': sha(out),
        'rows': len(targets), 'generation_kwh': float(values.sum()),
        'method': 'Replay 2023 solar on the 2025 local-demand UTC clock by matching UTC month, day, hour and minute. First target hour uses the source December 31 hour (cyclic boundary). No averaging, weather prediction or lost energy.',
        'limitations': 'Hypothetical model yield, not measured existing A160 generation. 2023 weather replayed onto 2025: no same-weather demand. The 30-minute PVGIS sample is paired with the containing demand clock hour, not exact interval overlap. Scenario-only, no agreement or billing eligibility.',
    }
    (DEST / 'solar_replay.provenance.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    print(f'Research-only replay: {len(targets)} hours, {values.sum():,.1f} kWh -> {out}')
    return out


if __name__ == '__main__':
    build()
