# Fairweather

Compares three truck routes by the weather the truck meets on each one, and
recommends the safest. React and TypeScript in front, Django REST behind.

**Live: https://weather.haseebadnan.com**

## Run it

Needs Python 3.13+ and Node 22+. No API keys.

```
make install
make api     # http://localhost:8000
make web     # http://localhost:5173, open this one
make tests
make lint
```

Or run the production build: `docker build -t fairweather . && docker run -p
8000:8000 -e DJANGO_SECRET_KEY=change-me fairweather`, then open
http://localhost:8000.

## How a trip gets planned

1. **Locate.** City names resolve from a local US Census table. Other text
   goes to Nominatim.
2. **Route.** OSRM returns up to three alternatives, and often fewer or near
   copies. The app fills the gap by routing through a town to either side of
   the direct line. It drops routes that share over 90% of their road with a
   picked one, double back, or take over 1.6 times the fastest.
3. **Place checkpoints.** One every 10, 25 or 50 miles, plus the destination.
   OSRM gives the time of every road segment, so each checkpoint gets its own
   arrival time.
4. **Read the weather.** Open-Meteo's hourly forecast, at the hour the truck
   arrives. Wind is interpolated between hours. Rain and snow use the total
   for the hour in progress.
5. **Rate the risk.** The worst of wind, rain and snow, after the load rules.
6. **Recommend.** Compare routes on each criterion in order. The first
   difference wins.

| Part | File |
| --- | --- |
| Risk table and load rules | `backend/trips/services/risk.py` |
| Recommendation | `backend/trips/services/recommendation.py` |
| Three distinct routes | `backend/trips/services/route_options.py` |
| Checkpoints and arrival times | `backend/trips/services/trip_planner.py` |
| Heatmap grid | `backend/trips/services/heatmap.py` |
| Heatmap drawing | `frontend/src/map/heatmapPainter.ts` |

## Decisions where the brief leaves room

- **No travel miles rank first**, ahead of the brief's four criteria. The
  brief does not say where they go, and a road closed to the truck is worse
  than a severe one. If every route has them, the app says not to leave.
- **Average risk** is weighted by miles, from 0 (low) to 4 (no travel).
- **Each checkpoint speaks for the road** up to halfway to its neighbours.
  That turns points into severe and high miles.
- **Edges of the table.** A value on a shared edge takes the higher level, so
  rain of 0.25 is high. No travel needs more than 1.00 of rain or 3.0 of
  snow, as the table says.
- **Wind means sustained wind.** Gusts show on the map and do not change the
  risk.

## Heatmap speed

One request loads all 49 hours for a grid around the routes. The browser works
out once which grid cells feed each pixel, then redraws a small canvas per
slider step. Dragging makes no network calls. Colors change exactly at the
risk limits for the chosen load.

## API

| Call | Body or query |
| --- | --- |
| `POST /api/v1/trips/` | `origin`, `destination`, `departure` (origin clock), `load_lb`, `interval_miles` |
| `POST /api/v1/heatmap/` | `origin`, `destination`, `start` |
| `GET /api/v1/places/` | `?q=chi` |

## Limits

- OSRM's public server routes cars. It ignores truck height, weight and speed
  limits. Set `OSRM_BASE_URL` to a server with a truck profile for real use.
- Drive times have no rest stops. A 50 hour trip needs several by law.
- Departures go up to 7 days ahead, where forecasts stay useful.
- Open-Meteo's free tier allows 600 points a minute. Trips over about 900
  miles share forecast points between nearby checkpoints to fit.
- A few places have one road. Miami to Key West shows one route.

Data: OSRM, Open-Meteo, OpenStreetMap, OpenFreeMap, US Census Bureau.
