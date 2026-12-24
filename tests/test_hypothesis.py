import salat
import datetime as dt
from salat.methods import CalculationMethod, AsrMethod
from hypothesis import assume, given, settings, strategies as st


EXPECTED_KEYS = ["fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"]


def _assume_valid_makkah_date(calc_method: CalculationMethod, date: dt.date) -> None:
    # hijridate only supports dates 1 August 1924 CE to 16 November 2077 CE;
    # MakkahMethod looks up date + 1 day for the Hijri day beginning at Maghrib.
    if calc_method == CalculationMethod.MAKKAH:
        assume(dt.date(1924, 8, 1) <= date <= dt.date(2077, 11, 15))


@settings(deadline=None, max_examples=1000)
@given(
    calc_method=st.sampled_from(CalculationMethod),
    asr_method=st.sampled_from(AsrMethod),
    date=st.dates(
        min_value=dt.date(1900, 1, 1),
        max_value=dt.date(2100, 12, 31)
    ),
    timezone=st.timezones(),
    longitude=st.floats(min_value=-180.0, max_value=180.0),
    latitude=st.floats(min_value=-90.0, max_value=90.0)
)
def test_prayer_times_execution(calc_method, asr_method, date, timezone, longitude, latitude):
    """
    Tests that salat.calc_times executes without raising exceptions and satisfies
    core invariants for a wide range of geographical and temporal inputs.
    """
    _assume_valid_makkah_date(calc_method, date)

    try:
        pt = salat.PrayerTimes(calc_method, asr_method)
        times = pt.calc_times(date, timezone, longitude, latitude)
    except ValueError as error:
        # For certain altitudes and dates, the sun doesn't ever cross the horizon.
        if str(error) == "Sun does not reach altitude":
            return
        raise

    assert list(times.keys()) == EXPECTED_KEYS

    for t in times.values():
        assert t.tzinfo is not None
        assert t.tzinfo == timezone

    # Compare in UTC to avoid wall-clock ordering issues during DST fall-back folds.
    utc_times = [times[k].astimezone(dt.timezone.utc) for k in EXPECTED_KEYS]
    assert all(a < b for a, b in zip(utc_times, utc_times[1:]))

    assert times["dhuhr"].astimezone(timezone).date() == date


@settings(deadline=None, max_examples=300)
@given(
    calc_method=st.sampled_from(CalculationMethod),
    date=st.dates(
        min_value=dt.date(1900, 1, 1),
        max_value=dt.date(2100, 12, 31)
    ),
    timezone=st.timezones(),
    longitude=st.floats(min_value=-180.0, max_value=180.0),
    latitude=st.floats(min_value=-90.0, max_value=90.0)
)
def test_hanafi_asr_later_than_standard(calc_method, date, timezone, longitude, latitude):
    _assume_valid_makkah_date(calc_method, date)

    try:
        standard = salat.PrayerTimes(calc_method, AsrMethod.STANDARD).calc_times(
            date, timezone, longitude, latitude
        )
        hanafi = salat.PrayerTimes(calc_method, AsrMethod.HANAFI).calc_times(
            date, timezone, longitude, latitude
        )
    except ValueError as error:
        if str(error) == "Sun does not reach altitude":
            return
        raise

    assert hanafi["asr"].astimezone(dt.timezone.utc) > standard["asr"].astimezone(dt.timezone.utc)
