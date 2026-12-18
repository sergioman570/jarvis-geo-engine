"""Pure spherical geography math and coordinate conversion functions.

The engine is intentionally stateless and dependency-free. Coordinates are
``(latitude, longitude)`` pairs in decimal degrees. Distances and radii are in
metres by default; an explicit spherical radius can be supplied for other units
or bodies. All great-circle operations use a sphere, not the WGS84 ellipsoid.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from numbers import Real
from typing import Literal, TypeAlias

from .errors import (
    AntipodalPointsError,
    CoincidentPointsError,
    EmptyInputError,
    GeoError,
    InvalidCoordinateError,
    InvalidParameterError,
)
from .places import OTTAWA_PLACES, Place, PlaceDistance

Coordinate: TypeAlias = tuple[float, float]

# IUGG/WGS84 arithmetic mean radius R1, in metres (Moritz 1980; NGA WGS-84).
EARTH_RADIUS_M = 6_371_008.7714

_MAX_PRECISION = 12
_ANTIPODAL_TOLERANCE_RAD = 1e-14


def _finite_real(
    value: object,
    name: str,
    error_type: type[GeoError] = InvalidParameterError,
) -> float:
    """Return a finite float, rejecting bools and non-real types."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number")
    number = float(value)
    if not math.isfinite(number):
        raise error_type(f"{name} must be finite")
    return number


def _validate_coordinate(coordinate: object, name: str = "coordinate") -> Coordinate:
    """Validate and return a ``(latitude, longitude)`` pair."""
    if (
        isinstance(coordinate, (str, bytes))
        or not isinstance(coordinate, Sequence)
        or len(coordinate) != 2
    ):
        raise TypeError(f"{name} must be a (latitude, longitude) pair")
    latitude = _finite_real(coordinate[0], f"{name} latitude", InvalidCoordinateError)
    longitude = _finite_real(coordinate[1], f"{name} longitude", InvalidCoordinateError)
    if not -90.0 <= latitude <= 90.0:
        raise InvalidCoordinateError(
            f"{name} latitude must be between -90 and 90 degrees"
        )
    if not -180.0 <= longitude <= 180.0:
        raise InvalidCoordinateError(
            f"{name} longitude must be between -180 and 180 degrees"
        )
    return (latitude, longitude)


def _require_radius(value: object, name: str = "earth_radius") -> float:
    radius = _finite_real(value, name, InvalidParameterError)
    if radius <= 0.0:
        raise InvalidParameterError(f"{name} must be greater than zero")
    return radius


def _require_nonnegative(value: object, name: str) -> float:
    number = _finite_real(value, name, InvalidParameterError)
    if number < 0.0:
        raise InvalidParameterError(f"{name} must not be negative")
    return number


def _require_precision(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("precision must be an integer")
    if not 0 <= value <= _MAX_PRECISION:
        raise InvalidParameterError(
            f"precision must be between 0 and {_MAX_PRECISION}"
        )
    return value


def _require_axis(value: object) -> Literal["lat", "lon"]:
    if not isinstance(value, str):
        raise TypeError("axis must be 'lat' or 'lon'")
    if value not in ("lat", "lon"):
        raise InvalidParameterError("axis must be 'lat' or 'lon'")
    return value  # type: ignore[return-value]


def _clamp_unit(value: float) -> float:
    return max(-1.0, min(1.0, value))


def _clamp_latitude(value: float) -> float:
    return max(-90.0, min(90.0, value))


def _same_position(lat1: float, lon1: float, lat2: float, lon2: float) -> bool:
    """Return True when two coordinates denote the same point on the sphere."""
    if lat1 != lat2:
        return False
    if abs(lat1) == 90.0:
        return True
    return normalize_longitude(lon1) == normalize_longitude(lon2)


def _central_angle_rad(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the haversine central angle in radians, in ``[0, pi]``."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = phi2 - phi1
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    a = _clamp_unit(a)
    return 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def normalize_longitude(longitude: float) -> float:
    """Normalize a longitude to ``[-180, 180)``.

    ``180`` and ``-180`` both become ``-180``, and any finite multiple of 360
    is accepted. Non-finite or non-numeric input raises.
    """
    value = _finite_real(longitude, "longitude", InvalidParameterError)
    normalized = (value + 180.0) % 360.0 - 180.0
    if normalized == 0.0:
        return 0.0
    return normalized


@dataclass(frozen=True, slots=True)
class DMS:
    """Degrees, minutes, and seconds with an explicit sign.

    ``degrees``, ``minutes``, and ``seconds`` are magnitudes; ``sign`` is
    ``1`` or ``-1``. Keeping the sign separate preserves negative zero and
    unambiguous hemisphere formatting for sub-degree negative angles.
    """

    degrees: int
    minutes: int = 0
    seconds: float = 0.0
    sign: int = 1

    def __post_init__(self) -> None:
        if isinstance(self.degrees, bool) or not isinstance(self.degrees, int):
            raise TypeError("degrees must be an integer")
        if isinstance(self.minutes, bool) or not isinstance(self.minutes, int):
            raise TypeError("minutes must be an integer")
        if isinstance(self.seconds, bool) or not isinstance(self.seconds, Real):
            raise TypeError("seconds must be a real number")
        if isinstance(self.sign, bool) or not isinstance(self.sign, int):
            raise TypeError("sign must be an integer")

        degrees = self.degrees
        minutes = self.minutes
        seconds = float(self.seconds)
        sign = self.sign

        if not math.isfinite(seconds):
            raise InvalidParameterError("seconds must be finite")
        if not 0 <= degrees <= 180:
            raise InvalidParameterError("degrees must be between 0 and 180")
        if not 0 <= minutes <= 59:
            raise InvalidParameterError("minutes must be between 0 and 59")
        if not 0.0 <= seconds < 60.0:
            raise InvalidParameterError("seconds must be at least 0 and less than 60")
        if seconds == 0.0:
            seconds = 0.0
        if sign not in (-1, 1):
            raise InvalidParameterError("sign must be 1 or -1")
        if degrees == 180 and (minutes != 0 or seconds != 0.0):
            raise InvalidParameterError(
                "180 degrees cannot have nonzero minutes or seconds"
            )

        object.__setattr__(self, "seconds", seconds)

    @property
    def hemisphere_latitude(self) -> str:
        """Return ``N`` or ``S`` for a latitude-style angle."""
        return "N" if self.sign >= 0 else "S"

    @property
    def hemisphere_longitude(self) -> str:
        """Return ``E`` or ``W`` for a longitude-style angle."""
        return "E" if self.sign >= 0 else "W"


@dataclass(frozen=True, slots=True)
class DMSCoordinate:
    """A latitude/longitude pair in degrees, minutes, and seconds."""

    latitude: DMS
    longitude: DMS

    def __post_init__(self) -> None:
        if not isinstance(self.latitude, DMS):
            raise TypeError("latitude must be a DMS instance")
        if not isinstance(self.longitude, DMS):
            raise TypeError("longitude must be a DMS instance")
        latitude = self.latitude
        longitude = self.longitude
        if latitude.degrees > 90 or (
            latitude.degrees == 90
            and (latitude.minutes != 0 or latitude.seconds != 0.0)
        ):
            raise InvalidCoordinateError(
                "latitude DMS must be between 90 degrees south and 90 degrees north"
            )
        if longitude.degrees > 180 or (
            longitude.degrees == 180
            and (longitude.minutes != 0 or longitude.seconds != 0.0)
        ):
            raise InvalidCoordinateError(
                "longitude DMS must be between 180 degrees west and 180 degrees east"
            )


@dataclass(frozen=True, slots=True)
class BoundingBox:
    """A latitude/longitude bounding box.

    ``west > east`` marks a box that crosses the antimeridian. The one box with
    ``west == -180`` and ``east == 180`` spans every longitude (for example a
    cap around a pole). Bounds are inclusive.
    """

    south: float
    west: float
    north: float
    east: float

    def __post_init__(self) -> None:
        south = _finite_real(self.south, "south", InvalidCoordinateError)
        west = _finite_real(self.west, "west", InvalidCoordinateError)
        north = _finite_real(self.north, "north", InvalidCoordinateError)
        east = _finite_real(self.east, "east", InvalidCoordinateError)

        if not -90.0 <= south <= 90.0:
            raise InvalidCoordinateError("south must be between -90 and 90 degrees")
        if not -90.0 <= north <= 90.0:
            raise InvalidCoordinateError("north must be between -90 and 90 degrees")
        if not -180.0 <= west <= 180.0:
            raise InvalidCoordinateError("west must be between -180 and 180 degrees")
        if not -180.0 <= east <= 180.0:
            raise InvalidCoordinateError("east must be between -180 and 180 degrees")
        if south > north:
            raise InvalidCoordinateError("south must not be greater than north")

        full_world_longitudes = west == -180.0 and east == 180.0
        if not full_world_longitudes:
            west = normalize_longitude(west)
            east = normalize_longitude(east)

        object.__setattr__(self, "south", south)
        object.__setattr__(self, "west", west)
        object.__setattr__(self, "north", north)
        object.__setattr__(self, "east", east)

    @property
    def crosses_antimeridian(self) -> bool:
        """Return True when the longitude interval wraps through ±180."""
        return self.west > self.east

    @property
    def longitude_span(self) -> float:
        """Return the eastward longitude width of the box, in degrees."""
        if self.west == -180.0 and self.east == 180.0:
            return 360.0
        if self.west <= self.east:
            return self.east - self.west
        return (180.0 - self.west) + (self.east + 180.0)


def haversine_distance(
    start: Coordinate,
    end: Coordinate,
    *,
    earth_radius: float = EARTH_RADIUS_M,
) -> float:
    """Return the great-circle distance from ``start`` to ``end``.

    Uses the haversine formula in its ``atan2`` form for numerical stability at
    small distances. The result is in the same unit as ``earth_radius`` (metres
    by default).
    """
    lat1, lon1 = _validate_coordinate(start, "start")
    lat2, lon2 = _validate_coordinate(end, "end")
    radius = _require_radius(earth_radius)
    if _same_position(lat1, lon1, lat2, lon2):
        return 0.0
    distance = radius * _central_angle_rad(lat1, lon1, lat2, lon2)
    if not math.isfinite(distance):
        raise OverflowError("distance exceeds the finite float range")
    return distance


def initial_bearing(start: Coordinate, end: Coordinate) -> float:
    """Return the initial great-circle bearing from ``start`` to ``end``.

    The result is in degrees clockwise from true north, in ``[0, 360)``.
    Coincident positions have no unique bearing and raise
    :class:`CoincidentPointsError`.
    """
    lat1, lon1 = _validate_coordinate(start, "start")
    lat2, lon2 = _validate_coordinate(end, "end")
    if _same_position(lat1, lon1, lat2, lon2):
        raise CoincidentPointsError("bearing is undefined for coincident points")

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dlambda = math.radians(lon2 - lon1)
    y = math.sin(dlambda) * math.cos(phi2)
    x = (
        math.cos(phi1) * math.sin(phi2)
        - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    )
    bearing = math.degrees(math.atan2(y, x)) % 360.0
    if bearing >= 360.0 or bearing == 0.0:
        return 0.0
    return bearing


def midpoint(start: Coordinate, end: Coordinate) -> Coordinate:
    """Return the spherical midpoint of the shortest great-circle arc.

    Antipodal points have infinitely many midpoints and raise
    :class:`AntipodalPointsError`. The returned longitude is normalized.
    """
    lat1, lon1 = _validate_coordinate(start, "start")
    lat2, lon2 = _validate_coordinate(end, "end")
    if _same_position(lat1, lon1, lat2, lon2):
        return (lat1, normalize_longitude(lon1))

    if math.pi - _central_angle_rad(lat1, lon1, lat2, lon2) <= _ANTIPODAL_TOLERANCE_RAD:
        raise AntipodalPointsError(
            "midpoint is not unique for antipodal points"
        )

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    lambda1 = math.radians(lon1)
    dlambda = math.radians(lon2 - lon1)
    bx = math.cos(phi2) * math.cos(dlambda)
    by = math.cos(phi2) * math.sin(dlambda)
    lat_mid = math.atan2(
        math.sin(phi1) + math.sin(phi2),
        math.hypot(math.cos(phi1) + bx, by),
    )
    lon_mid = lambda1 + math.atan2(by, math.cos(phi1) + bx)
    return (
        _clamp_latitude(math.degrees(lat_mid)),
        normalize_longitude(math.degrees(lon_mid)),
    )


def destination_point(
    start: Coordinate,
    bearing: float,
    distance_m: float,
    *,
    earth_radius: float = EARTH_RADIUS_M,
) -> Coordinate:
    """Return the point reached from ``start`` along a great circle.

    ``bearing`` is degrees clockwise from true north and may be any finite
    value. ``distance_m`` must be finite and non-negative, in the same unit as
    ``earth_radius``. Distances at or beyond half a circumference follow the
    same great-circle formula.
    """
    lat1, lon1 = _validate_coordinate(start, "start")
    bearing_value = _finite_real(bearing, "bearing", InvalidParameterError)
    distance = _require_nonnegative(distance_m, "distance_m")
    radius = _require_radius(earth_radius)
    if distance == 0.0:
        return (lat1, normalize_longitude(lon1))

    angular_distance = distance / radius
    if not math.isfinite(angular_distance):
        raise OverflowError("angular distance exceeds the finite float range")

    phi1 = math.radians(lat1)
    lambda1 = math.radians(lon1)
    theta = math.radians(bearing_value)
    sin_angle = math.sin(angular_distance)
    cos_angle = math.cos(angular_distance)
    lat2 = math.asin(
        _clamp_unit(
            math.sin(phi1) * cos_angle
            + math.cos(phi1) * sin_angle * math.cos(theta)
        )
    )
    lon2 = lambda1 + math.atan2(
        math.sin(theta) * sin_angle * math.cos(phi1),
        cos_angle - math.sin(phi1) * math.sin(lat2),
    )
    return (
        _clamp_latitude(math.degrees(lat2)),
        normalize_longitude(math.degrees(lon2)),
    )


def bounding_box(
    center: Coordinate,
    radius_m: float,
    *,
    earth_radius: float = EARTH_RADIUS_M,
) -> BoundingBox:
    """Return a latitude/longitude box containing the spherical cap.

    The cap is every point within ``radius_m`` of ``center``. The returned box
    is a prefilter: its corners can lie outside the circle, so use
    :func:`point_in_radius` for an exact test. Antimeridian crossing, polar
    caps, zero radius, and caps covering the whole sphere are handled.
    """
    latitude, longitude = _validate_coordinate(center, "center")
    radius_m_value = _require_nonnegative(radius_m, "radius_m")
    radius = _require_radius(earth_radius)

    if radius_m_value == 0.0:
        normalized = normalize_longitude(longitude)
        return BoundingBox(latitude, normalized, latitude, normalized)

    angular_radius = radius_m_value / radius
    if angular_radius >= math.pi:
        return BoundingBox(-90.0, -180.0, 90.0, 180.0)

    phi = math.radians(latitude)
    lat_min = phi - angular_radius
    lat_max = phi + angular_radius
    south = _clamp_latitude(math.degrees(lat_min))
    north = _clamp_latitude(math.degrees(lat_max))

    if lat_min <= -math.pi / 2.0 or lat_max >= math.pi / 2.0:
        return BoundingBox(south, -180.0, north, 180.0)

    cos_phi = math.cos(phi)
    ratio = math.sin(angular_radius) / cos_phi if cos_phi != 0.0 else 1.0
    if ratio >= 1.0:
        return BoundingBox(south, -180.0, north, 180.0)

    delta_longitude = math.degrees(math.asin(_clamp_unit(ratio)))
    west = normalize_longitude(longitude - delta_longitude)
    east = normalize_longitude(longitude + delta_longitude)
    return BoundingBox(south, west, north, east)


def bounding_box_for_points(points: Iterable[Coordinate]) -> BoundingBox:
    """Return the smallest latitude/longitude box containing all points.

    Latitude bounds are the minimum and maximum input latitudes. Longitude
    bounds are the minimal circular arc covering the points, so clusters on
    both sides of the antimeridian produce a wrapping box instead of a nearly
    global one. Empty input raises :class:`EmptyInputError`.
    """
    if isinstance(points, (str, bytes)):
        raise TypeError("points must be an iterable of (latitude, longitude) pairs")
    try:
        iterator = iter(points)
    except TypeError as exc:
        raise TypeError(
            "points must be an iterable of (latitude, longitude) pairs"
        ) from exc

    coordinates: list[Coordinate] = []
    for index, point in enumerate(iterator):
        coordinates.append(_validate_coordinate(point, f"point {index}"))
    if not coordinates:
        raise EmptyInputError("bounding box requires at least one point")

    south = min(latitude for latitude, _ in coordinates)
    north = max(latitude for latitude, _ in coordinates)
    longitudes = sorted(
        normalize_longitude(longitude) for _, longitude in coordinates
    )

    count = len(longitudes)
    best_gap = -1.0
    best_start = 0.0
    best_end = 0.0
    for index in range(count):
        gap_start = longitudes[index]
        gap_end = (
            longitudes[index + 1]
            if index + 1 < count
            else longitudes[0] + 360.0
        )
        gap = gap_end - gap_start
        arc_start = longitudes[(index + 1) % count]
        arc_end = longitudes[index]
        if best_gap < 0.0 or gap > best_gap + 1e-12 or (
            abs(gap - best_gap) <= 1e-12 and arc_start < best_start - 1e-12
        ):
            best_gap = gap
            best_start = arc_start
            best_end = arc_end

    west = normalize_longitude(best_start)
    east = normalize_longitude(best_end)
    return BoundingBox(south, west, north, east)


def bounding_box_contains(box: BoundingBox, point: Coordinate) -> bool:
    """Return True when ``point`` lies inside or on the boundary of ``box``."""
    if not isinstance(box, BoundingBox):
        raise TypeError("box must be a BoundingBox")
    latitude, longitude = _validate_coordinate(point, "point")
    if latitude < box.south or latitude > box.north:
        return False

    normalized = normalize_longitude(longitude)
    if box.west == -180.0 and box.east == 180.0:
        return True
    if box.west <= box.east:
        return box.west <= normalized <= box.east
    return normalized >= box.west or normalized <= box.east


def point_in_radius(
    point: Coordinate,
    center: Coordinate,
    radius_m: float,
    *,
    earth_radius: float = EARTH_RADIUS_M,
) -> bool:
    """Return True when ``point`` is at most ``radius_m`` from ``center``.

    The test is inclusive and uses the same spherical haversine model as
    :func:`haversine_distance`.
    """
    radius_m_value = _require_nonnegative(radius_m, "radius_m")
    return (
        haversine_distance(point, center, earth_radius=earth_radius)
        <= radius_m_value
    )


def places_within_radius(
    center: Coordinate,
    radius_m: float,
    places: Iterable[Place] = OTTAWA_PLACES,
    *,
    earth_radius: float = EARTH_RADIUS_M,
) -> tuple[PlaceDistance, ...]:
    """Return places within ``radius_m`` of ``center``, nearest first.

    The default data is :data:`OTTAWA_PLACES`. Ordering is deterministic:
    distance ascending, then place name. The result is a tuple of
    :class:`PlaceDistance` values.
    """
    center_value = _validate_coordinate(center, "center")
    radius_m_value = _require_nonnegative(radius_m, "radius_m")
    radius = _require_radius(earth_radius)
    if isinstance(places, (str, bytes)):
        raise TypeError("places must be an iterable of Place values")
    try:
        iterator = iter(places)
    except TypeError as exc:
        raise TypeError("places must be an iterable of Place values") from exc

    matches: list[PlaceDistance] = []
    for index, place in enumerate(iterator):
        if not isinstance(place, Place):
            raise TypeError(f"places[{index}] must be a Place")
        distance = haversine_distance(
            place.coordinate, center_value, earth_radius=radius
        )
        if distance <= radius_m_value:
            matches.append(PlaceDistance(place, distance))
    matches.sort(key=lambda item: (item.distance_m, item.place.name))
    return tuple(matches)


def decimal_to_dms(value: float, *, precision: int = 4) -> DMS:
    """Convert decimal degrees to degrees, minutes, and seconds.

    ``precision`` is the number of decimal places kept in the seconds field
    (0 through 12). Rounding uses decimal half-up and carries into minutes and
    degrees, so a result never contains 60 seconds or 60 minutes. Values must
    be between -180 and 180 inclusive.
    """
    number = _finite_real(value, "value", InvalidParameterError)
    precision = _require_precision(precision)
    decimal_value = Decimal(str(number))
    sign = -1 if decimal_value.is_signed() else 1
    magnitude = abs(decimal_value)
    if magnitude > Decimal(180):
        raise InvalidParameterError("value must be between -180 and 180 degrees")

    quantum = Decimal(1).scaleb(-precision)
    total_seconds = (magnitude * Decimal(3600)).quantize(
        quantum, rounding=ROUND_HALF_UP
    )
    degrees = int(total_seconds // Decimal(3600))
    remainder = total_seconds - Decimal(degrees) * Decimal(3600)
    minutes = int(remainder // Decimal(60))
    seconds_decimal = remainder - Decimal(minutes) * Decimal(60)
    seconds = float(seconds_decimal)

    if seconds >= 60.0:
        seconds = 0.0
        minutes += 1
    if minutes >= 60:
        minutes = 0
        degrees += 1
    if degrees > 180:
        raise InvalidParameterError("value must be between -180 and 180 degrees")

    return DMS(degrees, minutes, seconds, sign)


def dms_to_decimal(value: DMS) -> float:
    """Convert a :class:`DMS` value to signed decimal degrees."""
    if not isinstance(value, DMS):
        raise TypeError("value must be a DMS instance")
    return float(
        value.sign
        * (value.degrees + value.minutes / 60.0 + value.seconds / 3600.0)
    )


def decimal_to_dms_coordinate(
    latitude: float,
    longitude: float,
    *,
    precision: int = 4,
) -> DMSCoordinate:
    """Convert decimal latitude/longitude to a :class:`DMSCoordinate`."""
    lat, lon = _validate_coordinate((latitude, longitude), "coordinate")
    return DMSCoordinate(
        decimal_to_dms(lat, precision=precision),
        decimal_to_dms(lon, precision=precision),
    )


def dms_coordinate_to_decimal(value: DMSCoordinate) -> Coordinate:
    """Convert a :class:`DMSCoordinate` to decimal ``(latitude, longitude)``."""
    if not isinstance(value, DMSCoordinate):
        raise TypeError("value must be a DMSCoordinate instance")
    latitude = dms_to_decimal(value.latitude)
    longitude = dms_to_decimal(value.longitude)
    if not -90.0 <= latitude <= 90.0:
        raise InvalidCoordinateError(
            "latitude DMS must be between 90 degrees south and 90 degrees north"
        )
    if not -180.0 <= longitude <= 180.0:
        raise InvalidCoordinateError(
            "longitude DMS must be between 180 degrees west and 180 degrees east"
        )
    return (latitude, longitude)


def _format_seconds(seconds: float, precision: int | None) -> str:
    if precision is not None:
        if precision == 0:
            return f"{seconds:02.0f}"
        return f"{seconds:0{3 + precision}.{precision}f}"

    text = f"{seconds:.{_MAX_PRECISION}f}".rstrip("0").rstrip(".")
    if not text:
        text = "0"
    if "." in text:
        whole, fraction = text.split(".", 1)
        return f"{whole.zfill(2)}.{fraction}"
    return text.zfill(2)


def format_dms(
    value: DMS,
    *,
    axis: Literal["lat", "lon"],
    precision: int | None = None,
) -> str:
    """Format a :class:`DMS` value with a latitude or longitude hemisphere.

    ``precision`` fixes the number of seconds decimals; when omitted, trailing
    zeroes are trimmed and at least two seconds digits are kept.
    """
    if not isinstance(value, DMS):
        raise TypeError("value must be a DMS instance")
    axis_value = _require_axis(axis)
    if precision is not None:
        precision = _require_precision(precision)

    if axis_value == "lat":
        if value.degrees > 90 or (
            value.degrees == 90
            and (value.minutes != 0 or value.seconds != 0.0)
        ):
            raise InvalidParameterError(
                "latitude DMS must be between 90 degrees south and 90 degrees north"
            )
        hemisphere = value.hemisphere_latitude
    else:
        hemisphere = value.hemisphere_longitude

    seconds_text = _format_seconds(value.seconds, precision)
    return (
        f"{value.degrees}°{value.minutes:02d}′{seconds_text}″{hemisphere}"
    )


def format_dms_coordinate(
    value: DMSCoordinate,
    *,
    precision: int | None = None,
) -> str:
    """Format a :class:`DMSCoordinate` as ``latitude, longitude`` DMS text."""
    if not isinstance(value, DMSCoordinate):
        raise TypeError("value must be a DMSCoordinate instance")
    return (
        f"{format_dms(value.latitude, axis='lat', precision=precision)}, "
        f"{format_dms(value.longitude, axis='lon', precision=precision)}"
    )
