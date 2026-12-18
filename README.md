# Jarvis Geo Engine

A dependency-free, pure Python geography-math engine: great-circle distance,
initial bearing, midpoint, destination point, bounding boxes, point-in-radius
checks, decimal ↔ degrees/minutes/seconds conversion, and a dozen real Ottawa
sample places. Python 3.10 or newer.

The engine is logic only. Every public function is stateless and deterministic,
does not mutate its inputs, and raises a clear error instead of inventing an
answer where the spherical geometry is undefined.

## Quick start

```python
import jarvis_geo_engine as geo

ottawa = (45.4215, -75.6972)
toronto = (43.6532, -79.3832)

geo.haversine_distance(ottawa, toronto)          # 352096.649... metres
geo.initial_bearing(ottawa, toronto)             # 237.361... degrees
geo.midpoint(ottawa, toronto)                    # (44.552..., -77.568...)
geo.destination_point(ottawa, 90, 1000)           # 1 km due east of Ottawa
geo.point_in_radius(toronto, ottawa, 353_000)     # True

box = geo.bounding_box(ottawa, 5_000)
geo.bounding_box_contains(box, toronto)           # False (distance is ~352 km)

dms = geo.decimal_to_dms_coordinate(45.42472222, -75.69944444, precision=2)
geo.format_dms_coordinate(dms)
# '45°25′29.00″N, 75°41′58.00″W'
geo.dms_coordinate_to_decimal(dms)
# (45.42472222222222, -75.69944444444445)

geo.places_within_radius((45.42472222, -75.69944444), 1_000)[0].place.name
# 'Parliament Hill'
```

Coordinates are always `(latitude, longitude)` pairs in decimal degrees.
Latitude is in `[-90, 90]`; input longitude is in `[-180, 180]`; computed
longitudes are normalized to `[-180, 180)`.

## CLI

Run without installing:

```sh
python3 -m jarvis_geo_engine distance 45.4215,-75.6972 43.6532,-79.3832
python3 -m jarvis_geo_engine bearing 0,0 0,1
python3 -m jarvis_geo_engine midpoint 0,0 0,10
python3 -m jarvis_geo_engine destination 0,0 90 111195.07973436874
python3 -m jarvis_geo_engine bbox 45.4215,-75.6972 5000 --json
python3 -m jarvis_geo_engine bbox-points 0,179 0,-179 --json
python3 -m jarvis_geo_engine bbox-contains -10,170,10,-170 0,175
python3 -m jarvis_geo_engine within 43.6532,-79.3832 45.4215,-75.6972 353000
python3 -m jarvis_geo_engine to-dms 45.42472222 -75.69944444 --precision 2
python3 -m jarvis_geo_engine from-dms 45 25 29 N 75 41 58 W
python3 -m jarvis_geo_engine places
python3 -m jarvis_geo_engine near 45.42472222,-75.69944444 1000
```

After installing the package (`pip install .`), the same shell is available as
`jarvis-geo`.

* Coordinate arguments are comma-separated decimal pairs (`LAT,LON`).
* Distances and radii are metres; bearings are degrees clockwise from north.
* `--json` (before or after the command) prints machine-readable JSON.
* Human-readable coordinates print as `lat lon`; boxes print as
  `south west north east`; boolean checks print `true` or `false`.
* Exit code `0` means success; malformed input or an undefined geometric
  result exits with `2` and prints `error: ...` on stderr.

| Command | Engine function |
| --- | --- |
| `distance START END` | `haversine_distance` |
| `bearing START END` | `initial_bearing` |
| `midpoint START END` | `midpoint` |
| `destination START BEARING DISTANCE` | `destination_point` |
| `bbox CENTER RADIUS` | `bounding_box` |
| `bbox-points POINT ...` | `bounding_box_for_points` |
| `bbox-contains SOUTH,WEST,NORTH,EAST POINT` | `bounding_box_contains` |
| `within POINT CENTER RADIUS` | `point_in_radius` |
| `to-dms LAT LON [--precision N]` | `decimal_to_dms_coordinate` / `format_dms_coordinate` |
| `from-dms ...` | `dms_to_decimal` / `dms_coordinate_to_decimal` |
| `places` | `OTTAWA_PLACES` |
| `near CENTER RADIUS` | `places_within_radius` |

## Function inventory

| Public function | Returns |
| --- | --- |
| `normalize_longitude(longitude)` | Longitude wrapped into `[-180, 180)` |
| `haversine_distance(start, end, *, earth_radius=EARTH_RADIUS_M)` | Great-circle distance in metres (or in `earth_radius` units) |
| `initial_bearing(start, end)` | Initial bearing in degrees clockwise from true north, `[0, 360)` |
| `midpoint(start, end)` | Spherical midpoint of the shortest great-circle arc |
| `destination_point(start, bearing, distance_m, *, earth_radius=EARTH_RADIUS_M)` | Destination coordinate along a great circle |
| `bounding_box(center, radius_m, *, earth_radius=EARTH_RADIUS_M)` | `BoundingBox` enclosing the spherical cap |
| `bounding_box_for_points(points)` | Minimal `BoundingBox` containing every point |
| `bounding_box_contains(box, point)` | `bool`; inclusive bounds and antimeridian-aware |
| `point_in_radius(point, center, radius_m, *, earth_radius=EARTH_RADIUS_M)` | `bool`; inclusive haversine check |
| `places_within_radius(center, radius_m, places=OTTAWA_PLACES, *, earth_radius=EARTH_RADIUS_M)` | Tuple of `PlaceDistance`, nearest first |
| `decimal_to_dms(value, *, precision=4)` | `DMS` (unsigned parts plus sign) |
| `dms_to_decimal(value)` | Signed decimal degrees |
| `decimal_to_dms_coordinate(latitude, longitude, *, precision=4)` | `DMSCoordinate` |
| `dms_coordinate_to_decimal(value)` | `(latitude, longitude)` decimal pair |
| `format_dms(value, *, axis, precision=None)` | DMS string with `N/S` or `E/W` hemisphere |
| `format_dms_coordinate(value, *, precision=None)` | `latitude, longitude` DMS string |

Public value types: `BoundingBox`, `DMS`, `DMSCoordinate`, `Place`,
`PlaceDistance`, and the `Coordinate` type alias. Public data/constants:
`EARTH_RADIUS_M` and the 12-entry tuple `OTTAWA_PLACES`.

Domain errors derive from `GeoError` (itself a `ValueError`):
`InvalidCoordinateError`, `InvalidParameterError`, `CoincidentPointsError`,
`AntipodalPointsError`, and `EmptyInputError`. Wrong Python types (for example
`bool`, strings or malformed coordinate containers) raise `TypeError`.

## Choices that matter

**Spherical model, not an ellipsoid.** The engine uses a sphere with the
IUGG/WGS84 arithmetic mean radius `R1 = 6,371,008.7714 m` by default. This is
the right trade-off for a small pure-math engine, but it is still an
approximation: spherical errors are typically below 0.3% and can reach about
0.55% crossing the equator. For the Ottawa city-centre ↔ Toronto city-centre
example, the spherical haversine answer is `352,096.65 m`; an independent
WGS84/Vincenty reference is `352,697.07 m` (about 600 m, or 0.17%, higher).
For sub-metre geodetic work, use an ellipsoidal geodesic library instead.

**Haversine in `atan2` form.** `haversine_distance` computes the central angle
as `2 atan2(sqrt(a), sqrt(1-a))`, clamps the haversine term to avoid tiny
floating-point excursions, and uses the haversine formula rather than the
spherical law of cosines. It stays well-conditioned for very short distances
and returns an overflow error instead of silently producing infinity. The
known-answer test uses the Ottawa ↔ Toronto value within a stated `±500 m`
tolerance around the spherical reference, so it checks the model without
pretending to be ellipsoidal.

**Bearing is the initial bearing.** `initial_bearing` is the forward azimuth
at the start of the great-circle path, measured clockwise from true north.
Along a great circle the heading changes with position, so it is not a constant
compass heading and the reverse bearing need not be exactly the forward
bearing plus 180°. Coincident positions have no unique bearing and raise
`CoincidentPointsError`; identical poles are recognised even when their
longitude numbers differ. Cardinally aligned tests give 0°, 90°, 180°, and
270°, and northeast/southeast/southwest/northwest inputs are checked by
quadrant.

**Midpoint is the spherical midpoint.** The formula from Movable Type uses
the great-circle midpoint, not an average of latitude and longitude; at high
latitudes and across the antimeridian those differ. Exact (or numerically
indistinguishable, within `1e-14` radians) antipodal points have infinitely
many midpoints, so they raise `AntipodalPointsError` instead of returning an
arbitrary point. Identical positions return the normalized starting point.

**Destination distances are non-negative.** `destination_point` accepts any
finite bearing (normalized by trigonometry) and a finite `distance_m >= 0`.
Zero distance returns the normalized start. The forward great-circle formula
handles longitude wrapping and travel across a pole; distances at or beyond
half a circumference remain mathematically defined by the same formula. A
negative distance is rejected rather than silently meaning the opposite
bearing.

**Bounding boxes are first-cut filters.** `bounding_box(center, radius_m)`
uses the strict longitude-half-width formula
`Δλ = asin(sin δ / cos φ)` with angular radius `δ = radius_m / R`, not the
simpler `δ / cos φ` approximation. When the cap reaches a pole, the box spans
all longitudes; when it crosses the antimeridian, `west > east` (the
`crosses_antimeridian` property). A radius at least `πR` covers the whole
sphere. The box is a prefilter: its corners can lie outside the circle, so
`point_in_radius` is the exact membership test. `bounding_box_for_points`
computes latitude extrema plus the minimal circular longitude arc (the
complement of the largest longitude gap), which keeps antimeridian clusters
small; ties are resolved deterministically toward the smaller western edge.

**Longitudes are normalized only when computed.** Input longitudes are
validated in `[-180, 180]`, while outputs of `destination_point`, `midpoint`,
`bounding_box`, and `bounding_box_for_points` are normalized to
`[-180, 180)`. That half-open convention makes `-180` the canonical
antimeridian value and avoids duplicate endpoints. `normalize_longitude` can
wrap any finite longitude when a caller wants that explicitly.

**DMS uses decimal rounding and explicit signs.** Decimal ↔ DMS conversion
keeps the sign separate from the non-negative degrees/minutes/seconds
magnitudes, which preserves negative zero and avoids the classic ambiguity of
`-0° 30′`. Rounding uses `Decimal(str(value))` with `ROUND_HALF_UP` at the
requested seconds precision (0–12), then carries 60 seconds into minutes and
60 minutes into degrees. `decimal_to_dms` accepts angles in `[-180, 180]`;
coordinate wrappers additionally enforce latitude `[-90, 90]`. Hemisphere
formatting uses `N/S` for latitude and `E/W` for longitude. Conversion is
structured (`DMS` / `DMSCoordinate`); free-text DMS parsing is not included.

**Point-in-radius is inclusive.** `point_in_radius` returns true when the
haversine distance is `<= radius_m`; radius zero matches the identical
position. Results use the same spherical radius as the distance function.

**Sample data is static and attributed.** `OTTAWA_PLACES` contains exactly 12
places inside the Ottawa area with real coordinates, categories, and source
notes. It is demonstration data, not a geocoder and not suitable for
navigation. `places_within_radius` filters by exact haversine distance and
sorts by distance ascending, then name.

| Place | Latitude | Longitude | Source |
| --- | ---: | ---: | --- |
| Parliament Hill | 45.42472222 | -75.69944444 | Wikipedia: Parliament Hill |
| Rideau Hall | 45.443671 | -75.6863812 | OSM Nominatim: Rideau Hall grounds |
| ByWard Market | 45.4271 | -75.6923 | Wikipedia: ByWard Market |
| National Gallery of Canada | 45.429535 | -75.698906 | Wikipedia: National Gallery of Canada |
| Supreme Court of Canada | 45.4219329 | -75.7053229 | OSM Nominatim: Supreme Court of Canada |
| Canadian War Museum | 45.41722222 | -75.71722222 | Wikipedia: Canadian War Museum |
| Canadian Museum of Nature | 45.41266 | -75.68875 | Wikipedia: Canadian Museum of Nature |
| National Arts Centre | 45.423195 | -75.6933355 | OSM Nominatim: National Arts Centre |
| Ottawa City Hall | 45.421016 | -75.690018 | Wikipedia: Ottawa City Hall |
| TD Place Stadium | 45.39805556 | -75.68361111 | Wikipedia: TD Place Stadium |
| Dow's Lake | 45.394412 | -75.701551 | Wikipedia: Dow's Lake |
| Ottawa Macdonald–Cartier International Airport | 45.3225 | -75.66722222 | Wikipedia: Ottawa Macdonald–Cartier International Airport |

OpenStreetMap-derived rows are © OpenStreetMap contributors, available under
the Open Database License (ODbL).

## Research notes

The implementation choices were checked against these sources:

* Chris Veness, [Calculate distance and bearing between two Latitude/Longitude
  points](https://www.movable-type.co.uk/scripts/latlong.html) — haversine and
  `atan2` form, initial bearing, spherical midpoint, destination point, and the
  note that a spherical model has errors typically up to 0.3% (up to ~0.55%).
* Chris Veness, [Selecting points from a database by latitude/longitude within
  a bounding circle](https://www.movable-type.co.uk/scripts/latlong-db.html) —
  first-cut bounding boxes, the strict `asin(... / cos φ)` longitude bound, and
  the antimeridian caveat.
* [Haversine formula](https://en.wikipedia.org/wiki/Haversine_formula) —
  numerical conditioning of haversine versus the spherical law of cosines, the
  antipodal caveat, and the note that ellipsoidal methods are needed for
  better than roughly 0.5% accuracy.
* [Earth radius](https://en.wikipedia.org/wiki/Earth_radius) — IUGG/WGS84 mean
  radius `R1 = 6,371,008.7714 m` and the WGS84 ellipsoidal radii.
* Python [decimal](https://docs.python.org/3/library/decimal.html) —
  `ROUND_HALF_UP` for deterministic DMS rounding and carries.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The suite uses only `unittest` and covers:

* the Ottawa ↔ Toronto known-answer distance with a stated `±500 m` tolerance;
* one-degree and antipodal geometry, small-distance conditioning, custom
  radius scaling, overflow, symmetry, and antimeridian shortest paths;
* bearing quadrants, cardinal directions, poles, and coincident-point errors;
* midpoint equidistance, high-latitude great circles, antimeridian wrapping,
  symmetry, and antipodal errors;
* destination known answers, distance/bearing round trips, normalized
  bearings, antimeridian and pole-crossing cases, and invalid distances;
* bounding boxes around points and point sets, mid-latitude longitude shrink,
  antimeridian wrapping, polar caps, whole-world caps, deterministic ties, and
  empty/invalid input;
* inclusive point-in-radius behavior and validation;
* decimal/DMS known values, negative zero, second/minute carries, hemisphere
  formatting, precision limits, and coordinate round trips at precisions
  0, 2, 4, and 6;
* exactly 12 unique Ottawa places, real-coordinate area checks, 1 km/zero/huge
  radius queries, custom iterables, and source fields;
* public exports, exception hierarchy, input non-mutation, determinism, CLI
  success paths, JSON output, `--json` placement, and clean exit-code-2 errors.

## Layout

```text
jarvis_geo_engine/
  __init__.py      public exports and version
  __main__.py      python -m entry point
  cli.py           argparse shell
  core.py          pure geography math, DMS, bounding boxes
  errors.py        exception hierarchy
  places.py        twelve Ottawa sample places and Place types
  py.typed         inline typing marker
tests/
  test_core.py     known-answer, edge-case, and contract tests
  test_cli.py      subprocess tests for the shell
pyproject.toml     package metadata and jarvis-geo entry point
.freemilk/
  icon.png         simple app icon asset (compass/globe/route motif)
```

## Known gaps and limits

* The model is spherical. There are no WGS84 ellipsoidal geodesics (Vincenty,
  Karney), no rhumb-line calculations, no UTM/MGRS/geoid/elevation handling,
  and no datum transformations.
* DMS conversion is structured; a free-text DMS parser is not included. The
  CLI `from-dms` command takes explicit degree, minute, second, and hemisphere
  arguments.
* Bounding boxes are conservative prefilter rectangles, not tight spherical
  caps; use `point_in_radius` for exact membership.
* `OTTAWA_PLACES` is fixed sample data verified against its recorded sources;
  it is not live geocoding and should not be used for navigation.
* No map rendering, GeoJSON, route planning, polygon area, or spatial index is
  included.
