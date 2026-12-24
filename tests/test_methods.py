import salat
import datetime as dt
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo
import pytest
import pytz


PRAYTIMES_FIXTURE = Path(__file__).parent / "data" / "praytimes_reference.json"
PRAYTIMES_CASES = json.loads(PRAYTIMES_FIXTURE.read_text())["cases"]


@pytest.mark.parametrize("case", PRAYTIMES_CASES, ids=lambda c: c["id"])
def test_praytimes_reference(case):
    """Compare all 7 methods and both Asr schools against PrayTimes v3.2 (unrounded)."""
    calc_method = salat.CalculationMethod[case["method"]]
    asr_method = salat.AsrMethod[case["asr"]]
    date = dt.date.fromisoformat(case["date"])
    timezone = ZoneInfo(case["timezone"])

    pt = salat.PrayerTimes(calc_method, asr_method)
    times = pt.calc_times(date, timezone, case["longitude"], case["latitude"])

    for name, ref_iso in case["times_utc_iso"].items():
        ref_utc = dt.datetime.fromisoformat(ref_iso.replace("Z", "+00:00"))
        actual_utc = times[name].astimezone(dt.timezone.utc)
        assert math.isclose((actual_utc - ref_utc).total_seconds(), 0, abs_tol=2.0), (
            f"{case['id']} {name}: got {actual_utc.isoformat()}, ref {ref_utc.isoformat()}"
        )
        assert times[name].tzinfo == timezone


def test_makkah_ramadan_transitions():
    from hijridate import Hijri

    ramadan_start = Hijri(1447, 9, 1).to_gregorian()
    shawwal_start = Hijri(1447, 10, 1).to_gregorian()
    eve_ramadan = dt.date(ramadan_start.year, ramadan_start.month, ramadan_start.day) - dt.timedelta(days=1)
    day1_ramadan = dt.date(ramadan_start.year, ramadan_start.month, ramadan_start.day)
    eve_eid = dt.date(shawwal_start.year, shawwal_start.month, shawwal_start.day) - dt.timedelta(days=1)

    pt = salat.PrayerTimes(salat.CalculationMethod.MAKKAH)
    for date, expected_minutes in [
        (eve_ramadan, 120),
        (day1_ramadan, 120),
        (eve_eid, 90),
    ]:
        times = pt.calc_times(date, dt.timezone(dt.timedelta(hours=3)), 39.8262, 21.4225)
        offset = times["isha"].astimezone(dt.timezone.utc) - times["maghrib"].astimezone(dt.timezone.utc)
        assert offset == dt.timedelta(minutes=expected_minutes)


@pytest.mark.parametrize(
    "longitude,latitude,offset_hours",
    [
        (-157.43, 1.87, 14),    # Kiritimati, Kiribati
        (-171.76, -13.83, 13),  # Apia, Samoa
        (174.76, -36.85, 13),   # Auckland, NZ (NZDT)
        (-176.48, 0.19, -12),   # Baker Island
        (179.0, 0.0, -12),      # Synthetic extreme opposite sign
    ],
)
def test_date_line_opposite_sign_zones(longitude, latitude, offset_hours):
    date = dt.date(2026, 12, 24)
    tz = dt.timezone(dt.timedelta(hours=offset_hours))
    times = salat.PrayerTimes(salat.CalculationMethod.MWL).calc_times(
        date, tz, longitude, latitude
    )
    assert times["dhuhr"].astimezone(tz).date() == date
    utc_times = [t.astimezone(dt.timezone.utc) for t in times.values()]
    assert all(a < b for a, b in zip(utc_times, utc_times[1:]))
    for t in times.values():
        assert t.utcoffset() == dt.timedelta(hours=offset_hours)


@pytest.mark.parametrize("tz_factory", [ZoneInfo, pytz.timezone])
def test_dst_transitions(tz_factory):
    tz = tz_factory("America/New_York")
    pt = salat.PrayerTimes(salat.CalculationMethod.ISNA)
    lon, lat = -74.0060, 40.7128

    # Spring forward: 2026-03-08 02:00 EST (-5) -> 03:00 EDT (-4) (all prayers are after 02:00)
    before_spring = pt.calc_times(dt.date(2026, 3, 7), tz, lon, lat)
    on_spring = pt.calc_times(dt.date(2026, 3, 8), tz, lon, lat)
    assert all(t.utcoffset() == dt.timedelta(hours=-5) for t in before_spring.values())
    assert all(t.utcoffset() == dt.timedelta(hours=-4) for t in on_spring.values())
    assert on_spring["dhuhr"].date() == dt.date(2026, 3, 8)
    spring_utc = [t.astimezone(dt.timezone.utc) for t in on_spring.values()]
    assert all(a < b for a, b in zip(spring_utc, spring_utc[1:]))

    # Fall back: 2026-11-01 02:00 EDT (-4) -> 01:00 EST (-5) (all prayers are after 02:00)
    before_fall = pt.calc_times(dt.date(2026, 10, 31), tz, lon, lat)
    on_fall = pt.calc_times(dt.date(2026, 11, 1), tz, lon, lat)
    assert all(t.utcoffset() == dt.timedelta(hours=-4) for t in before_fall.values())
    assert all(t.utcoffset() == dt.timedelta(hours=-5) for t in on_fall.values())
    assert on_fall["dhuhr"].date() == dt.date(2026, 11, 1)
    fall_utc = [t.astimezone(dt.timezone.utc) for t in on_fall.values()]
    assert all(a < b for a, b in zip(fall_utc, fall_utc[1:]))


def test_high_latitudes():
    pt = salat.PrayerTimes(salat.CalculationMethod.MWL)
    oslo_tz = ZoneInfo("Europe/Oslo")

    # Equinox and winter work cleanly at 59.9°N
    for date in (dt.date(2026, 3, 21), dt.date(2026, 12, 21)):
        times = pt.calc_times(date, oslo_tz, 10.7522, 59.9139)
        utc_times = [t.astimezone(dt.timezone.utc) for t in times.values()]
        assert all(a < b for a, b in zip(utc_times, utc_times[1:]))

    # Summer solstice white night at 59.9°N never reaches -18°
    with pytest.raises(ValueError, match="Sun does not reach altitude"):
        pt.calc_times(dt.date(2026, 6, 21), oslo_tz, 10.7522, 59.9139)

    # London 2026-05-22 is the last day before MWL persistent twilight (isha crosses midnight to 05-23)
    london_tz = ZoneInfo("Europe/London")
    london = pt.calc_times(dt.date(2026, 5, 22), london_tz, -0.1278, 51.5074)
    london_utc = [t.astimezone(dt.timezone.utc) for t in london.values()]
    assert all(a < b for a, b in zip(london_utc, london_utc[1:]))
    assert london["isha"].date() == dt.date(2026, 5, 23)

    with pytest.raises(ValueError, match="Sun does not reach altitude"):
        pt.calc_times(dt.date(2026, 5, 23), london_tz, -0.1278, 51.5074)
