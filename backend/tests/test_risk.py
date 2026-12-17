import pytest

from trips.services.risk import Risk, Weather, assess

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Risk


def risk(load=10_000, wind=0.0, rain=0.0, snow=0.0, gust=0.0):
    return assess(Weather(wind, gust, rain, snow), load)


@pytest.mark.parametrize(
    "wind, expected",
    [
        (24.9, LOW),
        (25, MODERATE),
        (34.9, MODERATE),
        (35, HIGH),
        (44.9, HIGH),
        (45, SEVERE),
        (54.9, SEVERE),
        (55, NO_TRAVEL),
    ],
)
def test_wind_levels(wind, expected):
    assert risk(wind=wind).overall is expected


@pytest.mark.parametrize(
    "rain, expected",
    [
        (0.09, LOW),
        (0.10, MODERATE),
        (0.25, HIGH),
        (0.50, SEVERE),
        (1.00, SEVERE),
        (1.01, NO_TRAVEL),
    ],
)
def test_rain_levels(rain, expected):
    assert risk(rain=rain).overall is expected


@pytest.mark.parametrize(
    "snow, expected",
    [
        (0.4, LOW),
        (0.5, MODERATE),
        (1.0, HIGH),
        (2.0, SEVERE),
        (3.0, SEVERE),
        (3.1, NO_TRAVEL),
    ],
)
def test_snow_levels(snow, expected):
    assert risk(snow=snow).overall is expected


@pytest.mark.parametrize(
    "load, wind, expected",
    [
        (0, 55, NO_TRAVEL),
        (30_000, 45, SEVERE),
        (30_001, 45, NO_TRAVEL),
        (40_000, 35, HIGH),
        (40_001, 35, SEVERE),
        (40_001, 34.9, MODERATE),
    ],
)
def test_load_rules(load, wind, expected):
    assert risk(load=load, wind=wind).overall is expected


def test_worst_condition_sets_the_overall_risk():
    result = risk(wind=26, rain=0.6, snow=0.2)
    assert result.overall is SEVERE
    assert result.cause == "rain"


def test_no_cause_when_everything_is_low():
    assert risk().cause is None


def test_gusts_do_not_change_the_risk():
    assert risk(wind=10, gust=60).overall is LOW
