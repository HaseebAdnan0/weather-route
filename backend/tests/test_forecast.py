from datetime import UTC, date, datetime, timedelta

import numpy as np

from tests.conftest import make_forecast
from trips.services.forecast import forecast_points, weather_at
from trips.services.risk import Weather

DAY = date(2026, 12, 17)
MIDNIGHT = datetime(2026, 12, 17, tzinfo=UTC)


def test_wind_is_interpolated_between_hours():
    forecast = make_forecast(DAY, DAY, wind=lambda h: h * 10)
    when = MIDNIGHT + timedelta(hours=2, minutes=30)
    assert weather_at(forecast, when) == Weather(
        wind=25, gust=9, rain=0, snow=0
    )


def test_rain_is_read_from_the_hour_in_progress():
    # Open-Meteo stamps the rain that falls from 2:00 to 3:00 with 3:00.
    forecast = make_forecast(DAY, DAY, rain=lambda h: 0.4 if h == 3 else 0)
    during = MIDNIGHT + timedelta(hours=2, minutes=30)
    after = MIDNIGHT + timedelta(hours=3, minutes=10)
    assert weather_at(forecast, during) == Weather(5, 9, rain=0.4, snow=0)
    assert weather_at(forecast, after) == Weather(5, 9, rain=0, snow=0)


def test_no_weather_outside_the_forecast_or_in_a_gap():
    forecast = make_forecast(DAY, DAY, wind=lambda h: np.nan)
    assert weather_at(forecast, MIDNIGHT) is None
    assert weather_at(forecast, MIDNIGHT - timedelta(hours=1)) is None
    assert weather_at(forecast, MIDNIGHT + timedelta(days=2)) is None


def test_long_trips_share_forecast_points():
    lngs = np.linspace(-120, -75, 900)
    points = forecast_points(np.full(900, 40.0), lngs)
    assert len(points) == 900
    assert len(set(points)) <= 300
