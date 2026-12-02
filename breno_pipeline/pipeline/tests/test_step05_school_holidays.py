"""Step 05 school holidays in the rule-based demand shape (offline)."""
import numpy as np

from step05_forecast_demand import baseline_profiles as dm


def test_easter_sunday_known_years():
    assert str(dm.easter_sunday(2023)) == "2023-04-09"
    assert str(dm.easter_sunday(2024)) == "2024-03-31"
    assert str(dm.easter_sunday(2025)) == "2025-04-20"


def test_easter_holidays_match_the_2023_school_calendar():
    days = np.arange(np.datetime64("2023-03-30"), np.datetime64("2023-04-14"))
    hol = dm.easter_holidays(days)
    closed = [str(d) for d, h in zip(days, hol) if h]
    assert closed[0] == "2023-04-03" and closed[-1] == "2023-04-10" and len(closed) == 8   # Ordre EDU/113/2022


def test_school_shape_is_closed_at_easter():
    times = np.arange(np.datetime64("2023-01-01T00:30"), np.datetime64("2024-01-01T00:30"), np.timedelta64(1, "h"))
    school = dm.profile_shapes(times, profile_path="no/such/file.json")["school"]
    at = lambda s: school[np.where(times == np.datetime64(s))[0][0]]
    # Wednesday 11:00 UTC (13:00 local): open on 29 March, closed in Easter week (5 April)
    assert at("2023-04-05T11:30") < 0.2 * at("2023-03-29T11:30")
    assert at("2023-04-12T11:30") == at("2023-03-29T11:30")        # open again the week after


def test_demand_model_fit_names_what_blocks_each_building(tmp_path):
    # the A160 cluster (2 Dec 2026): a hotel is not covered (no hospitality kind), a school with no Catastro use and
    # housing with the wrong dwelling count need a fix first, an office with Catastro's office use is ready
    import json
    from step05_forecast_demand.baseline_profiles import demand_model_fit
    rep = tmp_path / "report.json"
    rep.write_text(json.dumps({"per_type": {t: {"model_mae_kwh_day": 1.0, "baseline_mae_kwh_day": 2.0}
                                            for t in ("office", "education", "household", "hospitality")},
                               "supply_points_per_type": {"office": 5, "education": 5, "household": 5, "hospitality": 5}}))
    assert demand_model_fit("Office", "4_1_office", report_path=rep)["status"] == "ready"
    hotel = demand_model_fit("Hospitality", "4_2_retail", report_path=rep)
    assert hotel["status"] == "not_covered" and hotel["pipeline_kind"] == "shop" and hotel["learned_type"] == "hospitality"
    school = demand_model_fit("Education", None, report_path=rep)
    assert school["status"] == "check" and school["pipeline_kind"] == "shop" and "school" in school["note"]
    homes = demand_model_fit("Residential", "1_residential", dwellings_catastro=1, dwellings_source=18, report_path=rep)
    assert homes["status"] == "check" and "18" in homes["note"]
    assert demand_model_fit("Residential", "1_residential", 18, 18, report_path=rep)["status"] == "ready"
