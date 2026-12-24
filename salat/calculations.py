import datetime as dt
from typing import Callable
import math


MAX_ITERATIONS = 1000
TIME_TOLERANCE_SECONDS = 1e-6


def eot_decl(time: dt.datetime) -> "tuple[dt.timedelta, float]":
    """Calculates the equation of time and Sun's declination at a given time.

    The term equation of time referes to the difference between mean solar time (what you would get
    if the sun had uniform motion along the celestial equator) and apparent solar time (what you
    would get by measuing the angle of the sun and calculating the time). This is because the
    ecliptic is tilted relative to Earth's equator and the Earth's orbit has eccentricity.
    See https://en.wikipedia.org/wiki/Equation_of_time

    The declination of the sun is the angle between the Sun's rays and the plane of Earth's equator.
    It's periodic with the orbit of Earth around the Sun.
    See https://en.wikipedia.org/wiki/Position_of_the_Sun

    Args:
        time (datetime): time to calculate equation of time and declination for

    Returns:
        timedelta: equation of time
        float: declination of sun (in radians)
    """
    # January 1, 2000 at noon in UTC
    utc = dt.timezone.utc
    epoch = dt.datetime(2000, 1, 1, 12, tzinfo=utc)
    days_since_epoch = (time - epoch).total_seconds() / 60 / 60 / 24

    # e = 0.016709
    # lam_p = 4.938201
    # epsilon = 0.409093

    # account for secular effets, for unecessary level of accuracy
    y100 = days_since_epoch / 36525  # centuries since epoch
    e = 1.6709e-2 - 4.193e-5 * y100 - 1.26e-7 * y100 ** 2
    lam_p = math.radians(282.93807 + 1.7195 * y100 + 3.025e-4 * y100 ** 2)
    epsilon = math.radians(23.4393 - 0.013 * y100 - 2e-7 * y100 ** 2 + 5e-7 * y100 ** 3)

    MD = 6.24004077  # M at epoch (Jan 1 2000 at noon)
    TY = 365.2596358  # days in a year
    D = days_since_epoch % TY
    M = MD + 2 * math.pi * D / TY
    M = M % (2 * math.pi)
    E = kepler_solve(M, e)

    nu = math.acos((math.cos(E) - e) / (1 - e * math.cos(E)))
    if E > math.pi:
        nu = 2 * math.pi - nu

    lam = nu + lam_p
    # put lam in range [0, 2*pi)
    lam = lam % (2 * math.pi)

    alpha = math.atan2(math.cos(epsilon) * math.sin(lam), math.cos(lam)) % (2 * math.pi)

    eot_rad = (M + lam_p - alpha + math.pi) % (2 * math.pi) - math.pi

    eot_min = eot_rad / (2 * math.pi) * 60 * 24
    eot = dt.timedelta(minutes=eot_min)
    decl = math.asin(math.sin(epsilon) * math.sin(lam))

    return eot, decl


def kepler_solve(M: float, e: float) -> float:
    """Solves Kepler's equation inverse problem for elliptical orbits.

    Args:
        M (float): mean anomaly
        e (float): eccentricity

    Returns:
        float: eccentric anomaly
    """
    if not 0 < e < 1:
        raise ValueError("Eccentricity of elliptical orbit required in range (0, 1)")

    # find E such that M = E - e*sin(E)
    E = M
    for _ in range(MAX_ITERATIONS):
        # E = M + e * math.sin(E)
        if math.isclose(E, M + e * math.sin(E), abs_tol=1e-12):
            return E
        
        E = E - (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    raise RuntimeError("Did not converge")


def calc_altitude(shadow_factor: float, declination: float, latitude: float) -> float:
    """Calculates altitude when shadow of object is shadow_factor times the height of the object
    plus the length at zenith.

    Args:
        shadow_factor (float): Multiplication factor from height to shadow length
        declination (float): Declination of sun in radians
        latitude (float): The latitude in degrees North

    Returns:
        float: The Sun's altitude above the horizon in radians
    """
    phi = math.radians(latitude)
    delta = declination

    # See https://en.wikipedia.org/wiki/Salah_times#Time_calculation
    shadow_factor_zenith = abs(math.tan(phi - delta))
    alt = math.atan(1 / (shadow_factor + shadow_factor_zenith))

    return alt


def timedelta_at_altitude(altitude: float, declination: float, latitude: float) -> dt.timedelta:
    """Calculates the difference from zenith to the time when Sun is at altitude.

    Args:
        altitude (float): Altitude of sun above the horizon in radians
        declination (float): Declination of sun in radians
        latitude (float): Latitude of position on Earth in degrees North

    Returns:
        timedelta: Offset from zenith. Note that this is always positive
    """
    alpha = altitude
    phi = math.radians(latitude)
    delta = declination

    numerator = math.sin(alpha) - math.sin(phi) * math.sin(delta)
    denominator = math.cos(phi) * math.cos(delta)
    cos_hour_rad = numerator / denominator
    if cos_hour_rad < -1 or cos_hour_rad > 1:
        raise ValueError("Sun does not reach altitude")

    hour_rad = math.acos(cos_hour_rad)
    hours = hour_rad / (2 * math.pi) * 24
    T = dt.timedelta(hours=hours)
    assert dt.timedelta() <= T <= dt.timedelta(hours=12)
    return T


def linear_interpolation(
    diff_function: Callable[[dt.datetime], dt.timedelta],
    guess1: dt.datetime,
    guess2: dt.datetime,
):
    """Uses linear interpolation to calculate when diff_function ouputs zero.

    More specifically, this uses the secant method to calculate guess such that diff_function(guess)
    is zero. For more information about the secant method
    See https://en.wikipedia.org/wiki/Secant_method

    Args:
        diff_function (Callable[[datetime, datetime], timedelta]): The function to find the root for
        guess1 (datetime): First guess
        guess2 (datetime): Second guess (cannot be the same as first guess)

    Returns:
        datetime: input to diff_function which results in zero timedelta output
    """
    if math.isclose((guess1 - guess2).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS):
        raise ValueError("guess1 and guess2 need to be different")

    # make guess1 left of guess2
    if guess2 < guess1:
        guess1, guess2 = guess2, guess1

    diff1 = diff_function(guess1)
    diff2 = diff_function(guess2)
    # stop iteration when both guesses converge
    for _ in range(MAX_ITERATIONS):
        if math.isclose((guess1 - guess2).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS):
            return guess1
        if diff1 == dt.timedelta(0):
            return guess1
        if diff2 == dt.timedelta(0):
            return guess2
        if diff2 == diff1:
            raise RuntimeError("Zero slope encountered; did not converge")

        guess3 = guess1 - diff1 * ((guess2 - guess1) / (diff2 - diff1))
        diff3 = diff_function(guess3)

        guess1, diff1 = guess2, diff2
        guess2, diff2 = guess3, diff3
    raise RuntimeError("Did not converge")


def time_zenith(
    date: dt.date,
    longitude: float,
    timezone: dt.tzinfo,
) -> dt.datetime:
    """Calculates time of Sun reaching its zenith on a date.

    Args:
        date (date): The calendar date in ``timezone`` for which the zenith should be found
        longitude (float): The longitude in degrees East
        timezone (tzinfo): Timezone interpreting ``date``

    Returns:
        datetime: The specific UTC time of zenith whose local date in ``timezone`` is ``date``
    """
    # Calculate when sun will be at zenith ignoring equation of time (eot)
    utc_noon = dt.datetime(date.year, date.month, date.day, 12, tzinfo=dt.timezone.utc)
    # Shift utc_noon so mean solar noon lands on `date` in `timezone`
    # (e.g. UTC+13/+14 zones with negative longitudes near the International Date Line).
    time_zenith_approx = utc_noon - dt.timedelta(hours=longitude / 15)
    day_shift = (date - time_zenith_approx.astimezone(timezone).date()).days
    if day_shift:
        utc_noon += dt.timedelta(days=day_shift)

    # The equation of time depends on the date (and therefore changes slightly
    # over the day) the time of zenith depends on the equation of time. therefore
    # this is a circular dependency, so use interpolation method to find
    # solution. However equation of time is periodic over year scales, so this
    # is not that necessary, but also only takes 3 iterations usually.

    # x is the datetime guess
    # f(x) is the difference between time calculated using the guess's
    #   eot and the guess itself
    # here x is guess and f(x) is diff (found with calc_difference)

    def solve_for_utc_noon(noon: dt.datetime) -> dt.datetime:
        approx = noon - dt.timedelta(hours=longitude / 15)

        def calc_difference(guess: dt.datetime) -> dt.timedelta:
            """Using guess to calculate eot, calculate the time of dhuhr, and return
            difference between guess and calculated dhuhr.
            """
            eot, _ = eot_decl(guess)
            actual = approx - eot
            return actual - guess

        # eot is usually between -14 to +16 minutes, so bound that by guess1 and guess2
        guess1 = approx - dt.timedelta(minutes=20)
        guess2 = approx + dt.timedelta(minutes=20)
        return linear_interpolation(calc_difference, guess1, guess2)

    zenith = solve_for_utc_noon(utc_noon)

    # Re-solve if EoT pushed zenith across local midnight
    final_shift = (date - zenith.astimezone(timezone).date()).days
    if final_shift:
        zenith = solve_for_utc_noon(utc_noon + dt.timedelta(days=final_shift))

    return zenith


def _solar_altitude(
    time: dt.datetime,
    mean_solar_noon: dt.datetime,
    latitude: float,
) -> "tuple[float, float]":
    """Returns (altitude_rad, declination_rad) of the Sun at ``time``."""
    eot, declination = eot_decl(time)
    apparent_noon = mean_solar_noon - eot
    hour_rad = (time - apparent_noon).total_seconds() / 86400 * 2 * math.pi
    phi = math.radians(latitude)
    sin_alt = (
        math.sin(phi) * math.sin(declination)
        + math.cos(phi) * math.cos(declination) * math.cos(hour_rad)
    )
    sin_alt = max(-1.0, min(1.0, sin_alt))
    return math.asin(sin_alt), declination


def _bisect_time(
    diff_function: Callable[[dt.datetime], float],
    low: dt.datetime,
    high: dt.datetime,
    rising: bool,
) -> dt.datetime:
    """Finds a root of ``diff_function`` in ``[low, high]`` via bisection."""
    f_low = diff_function(low)
    f_high = diff_function(high)
    if rising and (f_low > 0 or f_high < 0):
        raise ValueError("Sun does not reach altitude")
    if not rising and (f_low < 0 or f_high > 0):
        raise ValueError("Sun does not reach altitude")
    if f_low == 0:
        return low
    if f_high == 0:
        return high

    for _ in range(MAX_ITERATIONS):
        mid = low + (high - low) / 2
        if math.isclose((high - low).total_seconds(), 0, abs_tol=TIME_TOLERANCE_SECONDS):
            return mid
        f_mid = diff_function(mid)
        if f_mid == 0:
            return mid
        if (f_mid < 0) == (f_low < 0):
            low, f_low = mid, f_mid
        else:
            high, f_high = mid, f_high
    raise RuntimeError("Did not converge")


def time_altitude(
    zenith: dt.datetime,
    altitude: float,
    latitude: float,
    rising: bool,
) -> dt.datetime:
    """Calculates the time when Sun's altitude is as given.

    There are generally two times in a day when the Sun's altitude is a certain value, one when the
    Sun is rising and one when it is setting. Specify which one with the rising parameter.

    Args:
        zenith (datetime): The datetime corresponding to zenith of the day
        altitude (float): The desired altitude of the Sun above the horizon at the output time, in
            radians
        latitude (float): The latitude in degrees North
        rising (bool): Whether to calculate first time (before zenith, when Sun is rising) or to
            calculate the second time (after zenith, when sun is setting)

    Returns:
        datetime: The time on the given date when Sun's altitude is as given and it is either rising
            or setting, depending on value of rising
    """
    # Recover mean solar noon (without EoT) so EoT can be re-evaluated at each guess.
    eot_zenith, _ = eot_decl(zenith)
    mean_solar_noon = zenith + eot_zenith

    def calc_difference(guess: dt.datetime) -> float:
        alt, _ = _solar_altitude(guess, mean_solar_noon, latitude)
        return alt - altitude

    if rising:
        low = zenith - dt.timedelta(hours=12)
        high = zenith
    else:
        low = zenith
        high = zenith + dt.timedelta(hours=12)

    return _bisect_time(calc_difference, low, high, rising)


def time_shadow_factor(
    zenith: dt.datetime,
    shadow_factor: float,
    latitude: float,
    rising: bool,
) -> dt.datetime:
    """Calculates the time when shadow of an object is shadow_factor times its height, plus the
    length at zenith.

    Args:
        zenith (datetime): The datetime corresponding to the zenith of the day
        shadow_factor (float): Multiplication factor from height to shadow length
        latitude (float): The latitude in degrees North
        rising (bool): Whether to calculate first time (before zenith, when Sun is rising) or to
            calculate the second time (after zenith, when sun is setting)

    Returns:
        datetime: The time on the given date when shadow factor is as given and it is either rising
            or setting, depending on value of rising
    """
    eot_zenith, _ = eot_decl(zenith)
    mean_solar_noon = zenith + eot_zenith

    def calc_difference(guess: dt.datetime) -> float:
        alt, declination = _solar_altitude(guess, mean_solar_noon, latitude)
        target_alt = calc_altitude(shadow_factor, declination, latitude)
        return alt - target_alt

    if rising:
        low = zenith - dt.timedelta(hours=12)
        high = zenith
    else:
        low = zenith
        high = zenith + dt.timedelta(hours=12)

    return _bisect_time(calc_difference, low, high, rising)
