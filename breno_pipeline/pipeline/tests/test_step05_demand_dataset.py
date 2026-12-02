"""Team demand dataset (step05 demand_dataset.py, docs/DEMAND_DATA_CONTRACT.md) and its hooks in steps 04 and 07."""
import csv

import numpy as np
import pytest

from step05_forecast_demand import baseline_profiles as dm
from step05_forecast_demand import demand_dataset as dd

# the solar year as step 03 writes it: UTC, labelled at half past each hour, 2023
SOLAR = np.arange(np.datetime64("2023-01-01T00:30"), np.datetime64("2024-01-01T00:30"), np.timedelta64(60, "m"))


def _write(path, rows, time_col="timestamp_utc"):
    cols = ["scenario", "building_id", time_col, "demand_kwh", "data_origin", "energy_sharing_eligible"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


def _year(bid, values, year=2023, time_col="timestamp_utc", origin="MEASURED", eligible="true", scenario="base"):
    t = np.arange(np.datetime64(f"{year}-01-01T00:00"), np.datetime64(f"{year + 1}-01-01T00:00"), np.timedelta64(60, "m"))
    suffix = "Z" if time_col == "timestamp_utc" else ""
    return [[scenario, bid, f"{x}{suffix}", v, origin, eligible] for x, v in zip(t.astype(str), values(t))]


def test_a_clean_utc_year_lines_up_hour_by_hour(tmp_path):
    p = tmp_path / "d.csv"
    hour = lambda t: ((t - t.astype("datetime64[D]")).astype("timedelta64[h]").astype(int)).astype(float)
    _write(p, _year("B1", hour))                                         # kWh = the UTC hour of day
    data = dd.load(p)
    s = data[("B1", "base")]
    assert dd.errors(s) == [] and s.time_kind == "utc" and s.yearly_kwh == pytest.approx(11.5 * 8760)
    use, source = dd.demand(data, "B1", "base", SOLAR)
    assert source == "dataset:MEASURED:base" and len(use) == len(SOLAR)
    assert np.allclose(use, (SOLAR - SOLAR.astype("datetime64[D]")).astype("timedelta64[h]").astype(int))


def test_local_clock_hours_follow_barcelona_summer_time(tmp_path):
    # kWh = the LOCAL clock hour: 1.0 only at 12:00 local. In July (UTC+2) that is 10:30 UTC on the solar file.
    p = tmp_path / "d.csv"
    noon = lambda t: (((t - t.astype("datetime64[D]")).astype("timedelta64[h]").astype(int)) == 12).astype(float)
    _write(p, _year("B2", noon, time_col="timestamp_local"), time_col="timestamp_local")
    use, _ = dd.demand(dd.load(p), "B2", "base", SOLAR)
    july = (SOLAR >= np.datetime64("2023-07-10")) & (SOLAR < np.datetime64("2023-07-11"))
    jan = (SOLAR >= np.datetime64("2023-01-10")) & (SOLAR < np.datetime64("2023-01-11"))
    assert SOLAR[july][use[july] == 1.0][0] == np.datetime64("2023-07-10T10:30")
    assert SOLAR[jan][use[jan] == 1.0][0] == np.datetime64("2023-01-10T11:30")


def test_a_different_year_keeps_weekdays(tmp_path):
    # a 2025 meter year moved onto the 2023 solar year: Saturdays stay Saturdays (weekday 5)
    p = tmp_path / "d.csv"
    saturday = lambda t: (((t.astype("datetime64[D]").astype(int) + 3) % 7) == 5).astype(float)
    _write(p, _year("B3", saturday, year=2025))
    use, _ = dd.demand(dd.load(p), "B3", "base", SOLAR)
    _, weekday, _ = dm.local_hours(SOLAR)
    utc_weekday = (SOLAR.astype("datetime64[D]").astype(int) + 3) % 7
    assert use[utc_weekday == 5].mean() > 0.95 and use[utc_weekday == 2].max() == 0


def test_the_checks_catch_broken_series(tmp_path):
    p = tmp_path / "d.csv"
    rows = _year("OK", lambda t: np.ones(len(t)))
    short = _year("SHORT", lambda t: np.ones(len(t)))[:-5]
    neg = _year("NEG", lambda t: np.ones(len(t)))
    neg[10][3] = -1
    dup = _year("DUP", lambda t: np.ones(len(t)))
    dup[20][2] = dup[19][2]
    spike = _year("SPIKE", lambda t: np.ones(len(t)))
    spike[100][3] = 1000.0                                               # a unit error (Wh instead of kWh)
    _write(p, rows + short + neg + dup + spike)
    data = dd.load(p)
    assert dd.errors(data[("OK", "base")]) == []
    assert any("rows" in e for e in dd.errors(data[("SHORT", "base")]))
    assert any("negative" in e for e in dd.errors(data[("NEG", "base")]))
    assert any("duplicate" in e for e in dd.errors(data[("DUP", "base")]))
    assert any("units" in e for e in dd.errors(data[("SPIKE", "base")]))
    with pytest.raises(SystemExit):
        dd.demand(data, "NEG", "base", SOLAR)                            # a broken series is never used


def test_not_for_sharing_rows_are_refused_unless_allowed(tmp_path):
    p = tmp_path / "d.csv"
    _write(p, _year("SYN", lambda t: np.ones(len(t)), origin="SYNTHETIC_GOIENER_ANALOG", eligible="false"))
    data = dd.load(p)
    with pytest.raises(SystemExit):
        dd.demand(data, "SYN", "base", SOLAR)
    use, source = dd.demand(data, "SYN", "base", SOLAR, allow_ineligible=True)
    assert source.startswith("dataset:SYNTHETIC") and use.sum() == pytest.approx(8760)
    assert dd.demand(data, "NOT_THERE", "base", SOLAR) is None          # not in the dataset -> caller falls back


def test_step07_uses_the_dataset_and_falls_back_for_the_rest(tmp_path):
    from step07_share_energy.candidates import demand_for
    p = tmp_path / "d.csv"
    _write(p, _year("HOTEL_X", lambda t: np.full(len(t), 2.0)))
    data = dd.load(p)
    shapes = dm.profile_shapes(SOLAR)
    in_data = {"building_id": "h1", "dataset_id": "HOTEL_X", "use_type": "hotel"}
    use, source = demand_for(in_data, SOLAR, shapes, dataset=data)
    assert source == "dataset:MEASURED:base" and use.sum() == pytest.approx(2.0 * 8760)
    other = {"building_id": "s1", "use_type": "school", "yearly_kwh": "50000"}
    use, source = demand_for(other, SOLAR, shapes, dataset=data)
    assert source == "proxy_school" and use.sum() == pytest.approx(50000)
    with pytest.raises(SystemExit):                                      # a hotel needs a level: no kWh per m2 source
        demand_for({"building_id": "h2", "use_type": "hotel", "floor_m2": "1000"}, SOLAR, shapes)


def test_the_hotel_kind_behaves_like_a_hotel():
    shapes = dm.profile_shapes(SOLAR)
    _, weekday, _ = dm.local_hours(SOLAR)
    hotel, shop = shapes["hotel"], shapes["shop"]
    ratio = lambda s: s[weekday >= 5].sum() / 2 / (s[weekday < 5].sum() / 5)   # a weekend day / a weekday
    assert hotel.sum() == pytest.approx(1.0) and ratio(hotel) > 0.9 and ratio(shop) < ratio(hotel)
    assert dm.LEARNED_TYPE["hotel"] == "hospitality"


def test_the_a160_neighbours_are_ready_once_configured(tmp_path):
    import json
    rep = tmp_path / "report.json"
    rep.write_text(json.dumps({"per_type": {t: {"model_mae_kwh_day": 1.0, "baseline_mae_kwh_day": 2.0}
                                            for t in ("office", "education", "household", "hospitality")},
                               "supply_points_per_type": {t: 5 for t in ("office", "education", "household", "hospitality")}}))
    fit = dm.demand_model_fit
    assert fit("Hospitality", "4_2_retail", report_path=rep)["status"] == "check"           # Catastro says retail
    assert fit("Hospitality", "4_2_retail", report_path=rep, use_type="hotel")["status"] == "ready"
    assert fit("Education", None, report_path=rep)["status"] == "check"
    assert fit("Education", None, report_path=rep, use_type="school")["status"] == "ready"
    assert fit("Residential", "1_residential", 1, 18, report_path=rep)["status"] == "check"
    assert fit("Residential", "1_residential", 1, 18, report_path=rep, dwellings=18)["status"] == "ready"
    assert fit("Industry", None, report_path=rep)["status"] == "not_covered"
