import datetime as dt
import json
import math
from pathlib import Path

import pytest

import salat
from salat.calculations import eot_decl


FIXTURE_PATH = Path(__file__).parent / "data" / "solar_reference.json"
SOLAR_REF = json.loads(FIXTURE_PATH.read_text())


def _prayer_time_budget_seconds(latitude: float) -> float:
    abs_lat = abs(latitude)
    if abs_lat <= 25.0:
        return 2.0
    if abs_lat <= 45.0:
        return 2.5
    return 4.0


@pytest.mark.parametrize("case", SOLAR_REF["eot_decl_cases"], ids=lambda c: c["ut1"])
def test_eot_decl_vs_jpl_de421(case):
    """Verify eot_decl stays within its accuracy budget against JPL DE421 (UT1)."""
    instant = dt.datetime.fromisoformat(case["ut1"].replace("Z", "+00:00"))
    eot, decl = eot_decl(instant)

    eot_err = eot.total_seconds() - case["eot_seconds"]
    decl_err = math.degrees(decl) - case["decl_deg"]

    assert math.isclose(eot_err, 0.0, abs_tol=2.0), (
        f"{case['ut1']}: EoT err {eot_err:+.3f}s (got {eot.total_seconds():.3f}s, ref {case['eot_seconds']:.3f}s)"
    )
    assert math.isclose(decl_err, 0.0, abs_tol=0.01), (
        f"{case['ut1']}: decl err {decl_err:+.5f}° (got {math.degrees(decl):.5f}°, ref {case['decl_deg']:.5f}°)"
    )


@pytest.mark.parametrize("case", SOLAR_REF["prayer_time_cases"], ids=lambda c: c["id"])
def test_prayer_times_vs_jpl_de421(case):
    """Verify prayer times stay within latitude-based accuracy budgets vs JPL DE421 (UT1)."""
    pt = salat.PrayerTimes(
        salat.CalculationMethod[case["method"]],
        salat.AsrMethod[case["asr"]],
    )
    date = dt.date.fromisoformat(case["date"])
    times = pt.calc_times(date, dt.timezone.utc, case["longitude"], case["latitude"])
    tol = _prayer_time_budget_seconds(case["latitude"])

    for name, ref_iso in case["times_ut1_iso"].items():
        ref = dt.datetime.fromisoformat(ref_iso.replace("Z", "+00:00"))
        err_s = (times[name] - ref).total_seconds()
        assert math.isclose(err_s, 0.0, abs_tol=tol), (
            f"{case['id']} {name}: err {err_s:+.3f}s exceeds ±{tol:.1f}s budget"
        )
