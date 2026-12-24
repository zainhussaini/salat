import datetime as dt
import math
import pytest
from salat.calculations import *

EOT_MARGIN = 1 # seconds
KEPLER_SOLVE_MARGIN = 1e-3 # relative tolerance
ALTITUDE_MARGIN = 1e-5 # relative tolerance

def test_eot1():
    time = dt.datetime(2023, 1, 1, hour=12, tzinfo=dt.timezone.utc)
    # http://www.ppowers.com/EoT.htm
    eot_expected = dt.timedelta(minutes=-3, seconds=-27)

    eot, decl = eot_decl(time)
    assert math.isclose(eot.total_seconds(), eot_expected.total_seconds(), abs_tol=EOT_MARGIN)


def test_eot2():
    time = dt.datetime(2023, 5, 1, hour=12, tzinfo=dt.timezone.utc)
    # http://www.ppowers.com/EoT.htm
    eot_expected = dt.timedelta(minutes=2, seconds=52)

    eot, decl = eot_decl(time)
    assert math.isclose(eot.total_seconds(), eot_expected.total_seconds(), abs_tol=EOT_MARGIN)


def test_eot3():
    time = dt.datetime(2023, 9, 1, hour=12, tzinfo=dt.timezone.utc)
    # http://www.ppowers.com/EoT.htm
    eot_expected = dt.timedelta(seconds=-6)

    eot, decl = eot_decl(time)
    assert math.isclose(eot.total_seconds(), eot_expected.total_seconds(), abs_tol=EOT_MARGIN)


def test_kepler_solve():
    # http://www.jgiesen.de/kepler/kepler.html
    M = math.radians(27)
    e = 0.5
    E_expected = math.radians(48.43)
    E = kepler_solve(M, e)
    assert math.isclose(E, E_expected, rel_tol=KEPLER_SOLVE_MARGIN)


def test_calc_altitude1():
    latitude = 0
    declination = 0

    phi = math.radians(latitude)
    delta = declination
    zenith_alt = math.asin(math.sin(phi)*math.sin(delta) + math.cos(phi)*math.cos(delta))
    assert math.isclose(zenith_alt, math.pi/2, rel_tol=ALTITUDE_MARGIN)

    shadow_factor = 1
    alt = calc_altitude(shadow_factor, declination, latitude)
    assert math.isclose(alt, math.pi/4, rel_tol=ALTITUDE_MARGIN)

    shadow_factor = 2
    alt = calc_altitude(shadow_factor, declination, latitude)
    assert math.isclose(alt, 0.463648, rel_tol=ALTITUDE_MARGIN)


def test_calc_altitude2():
    latitude = 20
    declination = math.radians(latitude)

    phi = math.radians(latitude)
    delta = declination
    zenith_alt = math.asin(math.sin(phi)*math.sin(delta) + math.cos(phi)*math.cos(delta))
    assert math.isclose(zenith_alt, math.pi/2, rel_tol=ALTITUDE_MARGIN)

    shadow_factor = 1
    alt = calc_altitude(shadow_factor, declination, latitude)
    assert math.isclose(alt, math.pi/4, rel_tol=ALTITUDE_MARGIN)

    shadow_factor = 2
    alt = calc_altitude(shadow_factor, declination, latitude)
    assert math.isclose(alt, 0.463648, rel_tol=ALTITUDE_MARGIN)


def test_calc_altitude3():
    latitude = 20
    declination = 0

    phi = math.radians(latitude)
    delta = declination
    zenith_alt = math.asin(math.sin(phi)*math.sin(delta) + math.cos(phi)*math.cos(delta))
    assert math.isclose(zenith_alt, math.pi/2 - math.radians(latitude), rel_tol=ALTITUDE_MARGIN)
    shadow_factor_zenith = abs(math.tan(phi - delta))

    shadow_factor = 1
    alt = calc_altitude(shadow_factor, declination, latitude)
    total_shadow_factor = 1/math.tan(alt)
    assert math.isclose(total_shadow_factor, shadow_factor_zenith + shadow_factor, rel_tol=ALTITUDE_MARGIN)

    shadow_factor = 2
    alt = calc_altitude(shadow_factor, declination, latitude)
    total_shadow_factor = 1/math.tan(alt)
    assert math.isclose(total_shadow_factor, shadow_factor_zenith + shadow_factor, rel_tol=ALTITUDE_MARGIN)


def test_calc_altitude4():
    latitude = -20
    declination = 0

    phi = math.radians(latitude)
    delta = declination
    zenith_alt = math.asin(math.sin(phi)*math.sin(delta) + math.cos(phi)*math.cos(delta))
    assert math.isclose(zenith_alt, math.pi/2 - math.radians(abs(latitude)), rel_tol=ALTITUDE_MARGIN)
    shadow_factor_zenith = abs(math.tan(phi - delta))

    shadow_factor = 1
    alt = calc_altitude(shadow_factor, declination, latitude)
    total_shadow_factor = 1/math.tan(alt)
    assert math.isclose(total_shadow_factor, shadow_factor_zenith + shadow_factor, rel_tol=ALTITUDE_MARGIN)

    shadow_factor = 2
    alt = calc_altitude(shadow_factor, declination, latitude)
    total_shadow_factor = 1/math.tan(alt)
    assert math.isclose(total_shadow_factor, shadow_factor_zenith + shadow_factor, rel_tol=ALTITUDE_MARGIN)


def test_timedelta_at_altitude():
    # At the equator on equinox (decl=0), sunrise/sunset are 6 hours from zenith
    assert math.isclose(
        timedelta_at_altitude(0.0, 0.0, 0.0).total_seconds(),
        6 * 3600,
        abs_tol=1e-9,
    )
    # At 45° altitude on equator with decl=0, offset is 3 hours
    assert math.isclose(
        timedelta_at_altitude(math.pi / 4, 0.0, 0.0).total_seconds(),
        3 * 3600,
        abs_tol=1e-9,
    )
    # General case satisfies sin(alt) = sin(phi)*sin(decl) + cos(phi)*cos(decl)*cos(H)
    altitude = math.radians(-18.0)
    declination = math.radians(15.0)
    latitude = 40.0
    T = timedelta_at_altitude(altitude, declination, latitude)
    H = T.total_seconds() / 86400 * 2 * math.pi
    phi = math.radians(latitude)
    sin_alt = math.sin(phi) * math.sin(declination) + math.cos(phi) * math.cos(declination) * math.cos(H)
    assert math.isclose(math.asin(sin_alt), altitude, abs_tol=1e-12)

    # Unreachable altitude raises ValueError
    with pytest.raises(ValueError, match="Sun does not reach altitude"):
        timedelta_at_altitude(math.radians(-18.0), math.radians(23.4), 60.0)


def test_linear_interpolation():
    base = dt.datetime(2026, 1, 1, 0, tzinfo=dt.timezone.utc)
    target = base + dt.timedelta(hours=3, minutes=20)

    def f(t: dt.datetime) -> dt.timedelta:
        return t - target

    # Normal guess order
    root = linear_interpolation(f, base, base + dt.timedelta(hours=10))
    assert math.isclose((root - target).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS)

    # Reversed guess order
    root_rev = linear_interpolation(f, base + dt.timedelta(hours=10), base)
    assert math.isclose((root_rev - target).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS)

    # Identical guesses raise ValueError
    with pytest.raises(ValueError, match="guess1 and guess2 need to be different"):
        linear_interpolation(f, base, base)


def test_time_zenith1():
    date = dt.date(2000, 1, 1)
    longitude = 0
    zenith = time_zenith(date, longitude, dt.timezone.utc)

    # check that equation is satisfied
    utc_noon = dt.datetime(date.year, date.month, date.day, 12, tzinfo=dt.timezone.utc)
    eot, _ = eot_decl(zenith)
    zenith_calc = utc_noon - dt.timedelta(hours=longitude/15) - eot

    assert math.isclose((zenith_calc - zenith).total_seconds(), 0)

    # check that it's on the right day
    assert -12 < (zenith - utc_noon).total_seconds()/60/60 < 12


def test_time_zenith2():
    date = dt.date(2000, 1, 1)
    longitude = 179
    zenith = time_zenith(date, longitude, dt.timezone.utc)

    # check that equation is satisfied
    utc_noon = dt.datetime(date.year, date.month, date.day, 12, tzinfo=dt.timezone.utc)
    eot, _ = eot_decl(zenith)
    zenith_calc = utc_noon - dt.timedelta(hours=longitude/15) - eot

    assert math.isclose((zenith_calc - zenith).total_seconds(), 0)

    # check that it's on the right day
    assert -12 < (zenith - utc_noon).total_seconds()/60/60 < 12


def test_time_zenith3():
    date = dt.date(2000, 1, 1)
    longitude = -179
    zenith = time_zenith(date, longitude, dt.timezone.utc)

    # check that equation is satisfied
    utc_noon = dt.datetime(date.year, date.month, date.day, 12, tzinfo=dt.timezone.utc)
    eot, _ = eot_decl(zenith)
    zenith_calc = utc_noon - dt.timedelta(hours=longitude/15) - eot

    assert math.isclose((zenith_calc - zenith).total_seconds(), 0)

    # check that it's on the right day
    assert -12 < (zenith - utc_noon).total_seconds()/60/60 < 12


def test_time_zenith_local_dates():
    date = dt.date(2026, 12, 24)
    cases = [
        # (longitude, utc_offset_hours)
        (-157.43, 14),   # Kiritimati, Kiribati
        (-171.76, 13),   # Apia, Samoa
        (-175.20, 13),   # Nuku'alofa, Tonga
        (174.76, 13),    # Auckland, NZ (NZDT)
        (-176.48, -12),  # Baker Island
        (179.0, -12),    # Synthetic extreme opposite sign
    ]
    for longitude, offset_hours in cases:
        tz = dt.timezone(dt.timedelta(hours=offset_hours))
        zenith = time_zenith(date, longitude, tz)
        assert zenith.astimezone(tz).date() == date
        # Confirm transit equation still holds for the returned UTC instant
        eot, _ = eot_decl(zenith)
        noon = dt.datetime(
            zenith.year, zenith.month, zenith.day, 12, tzinfo=dt.timezone.utc
        )
        # Choose nearest UTC noon to zenith + longitude/15
        expected = noon - dt.timedelta(hours=longitude / 15) - eot
        diff = (expected - zenith).total_seconds()
        # Handle midnight wrap between zenith date and zenith + lon/15 date
        diff = ((diff + 43200) % 86400) - 43200
        assert math.isclose(diff, 0, abs_tol=1e-4)


def test_time_zenith_eot_midnight_crossing():
    # Near Nov 3, EoT is ~+16.4 min, which pushes +179°E mean noon (00:04 UTC) into the prior UTC day
    date = dt.date(2000, 11, 3)
    zenith = time_zenith(date, 179.0, dt.timezone.utc)
    assert zenith.date() == date


def test_time_altitude1():
    date = dt.date(2000, 1, 1)
    latitude = 0
    longitude = 0

    altitude = math.pi/4

    zenith = time_zenith(date, longitude, dt.timezone.utc)
    eot_z, _ = eot_decl(zenith)
    mean_solar_noon = zenith + eot_z

    time_alt = time_altitude(zenith, altitude, latitude, True)
    eot, declination = eot_decl(time_alt)
    time_alt_calc = mean_solar_noon - eot - timedelta_at_altitude(altitude, declination, latitude)
    assert math.isclose((time_alt_calc - time_alt).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS)

    time_alt = time_altitude(zenith, altitude, latitude, False)
    eot, declination = eot_decl(time_alt)
    time_alt_calc = mean_solar_noon - eot + timedelta_at_altitude(altitude, declination, latitude)
    assert math.isclose((time_alt_calc - time_alt).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS)


def test_time_altitude2():
    date = dt.date(2000, 1, 1)
    latitude = -60
    longitude = 150

    altitude = math.pi/6

    zenith = time_zenith(date, longitude, dt.timezone.utc)
    eot_z, _ = eot_decl(zenith)
    mean_solar_noon = zenith + eot_z

    rising = True
    time_alt = time_altitude(zenith, altitude, latitude, rising)
    eot, declination = eot_decl(time_alt)
    time_alt_calc = mean_solar_noon - eot - timedelta_at_altitude(altitude, declination, latitude)
    assert math.isclose((time_alt_calc - time_alt).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS)

    rising = False
    time_alt = time_altitude(zenith, altitude, latitude, rising)
    eot, declination = eot_decl(time_alt)
    time_alt_calc = mean_solar_noon - eot + timedelta_at_altitude(altitude, declination, latitude)
    assert math.isclose((time_alt_calc - time_alt).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS)


def test_time_shadow_factor():
    date = dt.date(2000, 1, 1)
    latitude = -60
    longitude = 150

    zenith = time_zenith(date, longitude, dt.timezone.utc)
    eot_z, _ = eot_decl(zenith)
    mean_solar_noon = zenith + eot_z

    shadow_factor = 1
    time_shadow = time_shadow_factor(zenith, shadow_factor, latitude, False)
    eot, declination = eot_decl(time_shadow)
    altitude = calc_altitude(shadow_factor, declination, latitude)
    time_shadow_calc = mean_solar_noon - eot + timedelta_at_altitude(altitude, declination, latitude)
    assert math.isclose((time_shadow_calc - time_shadow).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS)

    shadow_factor = 2
    time_shadow = time_shadow_factor(zenith, shadow_factor, latitude, False)
    eot, declination = eot_decl(time_shadow)
    altitude = calc_altitude(shadow_factor, declination, latitude)
    time_shadow_calc = mean_solar_noon - eot + timedelta_at_altitude(altitude, declination, latitude)
    assert math.isclose((time_shadow_calc - time_shadow).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS)


def test_time_altitude_dynamic_eot():
    # Late December has peak EoT drift (~30 s/day), exposing frozen-EoT error of ~6-12 s
    date = dt.date(2026, 12, 21)
    latitude = -60.0
    longitude = 0.0
    altitude = -math.radians(0.833)

    zenith = time_zenith(date, longitude, dt.timezone.utc)
    eot_z, _ = eot_decl(zenith)
    mean_solar_noon = zenith + eot_z

    for rising in (True, False):
        t = time_altitude(zenith, altitude, latitude, rising)
        eot_t, decl_t = eot_decl(t)
        expected = mean_solar_noon - eot_t + (
            -timedelta_at_altitude(altitude, decl_t, latitude)
            if rising
            else timedelta_at_altitude(altitude, decl_t, latitude)
        )
        assert math.isclose((expected - t).total_seconds(), 0, abs_tol=1e-3)


def test_time_shadow_factor_dynamic_eot():
    date = dt.date(2026, 12, 21)
    latitude = -33.8688
    longitude = 151.2093

    zenith = time_zenith(date, longitude, dt.timezone.utc)
    eot_z, _ = eot_decl(zenith)
    mean_solar_noon = zenith + eot_z

    for shadow_factor in (1, 2):
        t = time_shadow_factor(zenith, shadow_factor, latitude, False)
        eot_t, decl_t = eot_decl(t)
        altitude = calc_altitude(shadow_factor, decl_t, latitude)
        expected = mean_solar_noon - eot_t + timedelta_at_altitude(
            altitude, decl_t, latitude
        )
        assert math.isclose((expected - t).total_seconds(), 0, abs_tol=1e-3)


def test_time_altitude_high_latitude_twilight_boundary():
    # On these dates the Sun dips below -18° near midnight, but zenith's declination
    # pushes cos_H just below -1, causing unbracketed timedelta_at_altitude guesses to fail.
    altitude = math.radians(-18.0)
    cases = [
        (49.0, dt.date(2026, 6, 10)),
        (51.0, dt.date(2026, 5, 25)),
        (52.0, dt.date(2026, 5, 20)),
        (56.0, dt.date(2026, 5, 4)),
    ]
    for latitude, date in cases:
        zenith = time_zenith(date, 0.0, dt.timezone.utc)
        eot_z, _ = eot_decl(zenith)
        mean_solar_noon = zenith + eot_z

        t = time_altitude(zenith, altitude, latitude, True)
        eot_t, decl_t = eot_decl(t)
        expected = mean_solar_noon - eot_t - timedelta_at_altitude(
            altitude, decl_t, latitude
        )
        assert math.isclose((expected - t).total_seconds(), 0, abs_tol=1e-3)


def test_time_altitude_unreachable_raises():
    # White night: Sun never dips to -18° at 60°N on summer solstice
    zenith_summer = time_zenith(dt.date(2026, 6, 21), 0.0, dt.timezone.utc)
    with pytest.raises(ValueError, match="Sun does not reach altitude"):
        time_altitude(zenith_summer, math.radians(-18.0), 60.0, True)

    # Polar night: Sun never rises to -0.833° at 70°N on winter solstice
    zenith_winter = time_zenith(dt.date(2026, 12, 21), 0.0, dt.timezone.utc)
    with pytest.raises(ValueError, match="Sun does not reach altitude"):
        time_altitude(zenith_winter, math.radians(-0.833), 70.0, True)


def test_linear_interpolation_zero_slope():
    g1 = dt.datetime(2026, 1, 1, 0, tzinfo=dt.timezone.utc)
    g2 = dt.datetime(2026, 1, 1, 1, tzinfo=dt.timezone.utc)
    with pytest.raises(RuntimeError):
        linear_interpolation(lambda _: dt.timedelta(seconds=5), g1, g2)


def test_eot_decl_angle_wrap_and_solstices():
    # Years >= ~6500 overflow the old single `if eot_rad > pi: -= 2*pi` check by +24 hours
    for year in (1, 1900, 2026, 2500, 5000, 6500, 9999):
        eot, decl = eot_decl(dt.datetime(year, 3, 20, 12, tzinfo=dt.timezone.utc))
        assert -30 <= eot.total_seconds() / 60 <= 30
        assert -math.pi / 2 <= decl <= math.pi / 2

    # Check continuity across 2026 solstices and equinoxes (where cos(lam) crosses 0)
    for month, day in ((3, 20), (6, 21), (9, 22), (12, 21)):
        base = dt.datetime(2026, month, day, 0, tzinfo=dt.timezone.utc)
        prev = None
        for hour in range(49):
            eot, _ = eot_decl(base + dt.timedelta(hours=hour))
            sec = eot.total_seconds()
            if prev is not None:
                assert abs(sec - prev) < 5.0
            prev = sec


def test_kepler_solve_near_zero():
    for M in (0.0, 1e-16, 1e-12, 1e-8):
        for e in (0.016709, 0.5, 0.99):
            E = kepler_solve(M, e)
            assert math.isclose(E - e * math.sin(E), M, abs_tol=1e-12)


def test_polar_equinox_wrong_direction_raises():
    # Near the poles at the equinoxes, declination drift dominates hour angle so altitude
    # moves monotonically all day. Requesting the opposite crossing direction must fail
    # instead of returning a setting time for rising=True (or vice versa).
    horizon = -math.radians(50 / 60)

    z_sep25 = time_zenith(dt.date(2026, 9, 25), 0.0, dt.timezone.utc)
    for lat in (90.0, 89.99):
        with pytest.raises(ValueError, match="Sun does not reach altitude"):
            time_altitude(z_sep25, horizon, lat, rising=True)

    z_sep20 = time_zenith(dt.date(2026, 9, 20), 0.0, dt.timezone.utc)
    with pytest.raises(ValueError, match="Sun does not reach altitude"):
        time_altitude(z_sep20, horizon, -90.0, rising=False)

    # Also covers the exact-zero endpoint case (f_low == 0, f_high < 0)
    z_sep23 = time_zenith(dt.date(2026, 9, 23), 0.0, dt.timezone.utc)
    with pytest.raises(ValueError, match="Sun does not reach altitude"):
        time_shadow_factor(z_sep23, 1, 90.0, rising=True)
