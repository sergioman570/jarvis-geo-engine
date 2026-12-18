"""Curated Ottawa sample places with real coordinates.

The coordinates are static sample data for demonstrations and tests. They are
not a geocoder and should not be used for navigation. Sources are recorded on
each :class:`Place`; OpenStreetMap-derived rows are © OpenStreetMap contributors
under the Open Database License (ODbL).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real

from .errors import InvalidCoordinateError, InvalidParameterError


def _finite_real(value: object, name: str, error_type: type[ValueError]) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number")
    number = float(value)
    if not math.isfinite(number):
        raise error_type(f"{name} must be finite")
    return number


@dataclass(frozen=True, slots=True)
class Place:
    """A named place with a decimal-degree coordinate and a source note."""

    name: str
    category: str
    latitude: float
    longitude: float
    source: str

    def __post_init__(self) -> None:
        for field_name in ("name", "category", "source"):
            value = getattr(self, field_name)
            if not isinstance(value, str):
                raise TypeError(f"{field_name} must be a string")
            if not value.strip():
                raise InvalidParameterError(f"{field_name} must not be empty")

        latitude = _finite_real(self.latitude, "latitude", InvalidCoordinateError)
        longitude = _finite_real(self.longitude, "longitude", InvalidCoordinateError)
        if not -90.0 <= latitude <= 90.0:
            raise InvalidCoordinateError("latitude must be between -90 and 90 degrees")
        if not -180.0 <= longitude <= 180.0:
            raise InvalidCoordinateError("longitude must be between -180 and 180 degrees")
        object.__setattr__(self, "latitude", latitude)
        object.__setattr__(self, "longitude", longitude)

    @property
    def coordinate(self) -> tuple[float, float]:
        """Return the place as a ``(latitude, longitude)`` pair."""
        return (self.latitude, self.longitude)


@dataclass(frozen=True, slots=True)
class PlaceDistance:
    """A place paired with its computed distance from a query centre, in metres."""

    place: Place
    distance_m: float

    def __post_init__(self) -> None:
        if not isinstance(self.place, Place):
            raise TypeError("place must be a Place")
        distance = _finite_real(self.distance_m, "distance_m", InvalidParameterError)
        if distance < 0.0:
            raise InvalidParameterError("distance_m must not be negative")
        object.__setattr__(self, "distance_m", distance)


OTTAWA_PLACES: tuple[Place, ...] = (
    Place(
        "Parliament Hill",
        "government",
        45.42472222,
        -75.69944444,
        "Wikipedia: Parliament Hill",
    ),
    Place(
        "Rideau Hall",
        "government",
        45.443671,
        -75.6863812,
        "OpenStreetMap Nominatim: Rideau Hall grounds",
    ),
    Place(
        "ByWard Market",
        "market",
        45.4271,
        -75.6923,
        "Wikipedia: ByWard Market",
    ),
    Place(
        "National Gallery of Canada",
        "gallery",
        45.429535,
        -75.698906,
        "Wikipedia: National Gallery of Canada",
    ),
    Place(
        "Supreme Court of Canada",
        "government",
        45.4219329,
        -75.7053229,
        "OpenStreetMap Nominatim: Supreme Court of Canada",
    ),
    Place(
        "Canadian War Museum",
        "museum",
        45.41722222,
        -75.71722222,
        "Wikipedia: Canadian War Museum",
    ),
    Place(
        "Canadian Museum of Nature",
        "museum",
        45.41266,
        -75.68875,
        "Wikipedia: Canadian Museum of Nature",
    ),
    Place(
        "National Arts Centre",
        "arts",
        45.423195,
        -75.6933355,
        "OpenStreetMap Nominatim: National Arts Centre",
    ),
    Place(
        "Ottawa City Hall",
        "government",
        45.421016,
        -75.690018,
        "Wikipedia: Ottawa City Hall",
    ),
    Place(
        "TD Place Stadium",
        "stadium",
        45.39805556,
        -75.68361111,
        "Wikipedia: TD Place Stadium",
    ),
    Place(
        "Dow's Lake",
        "park",
        45.394412,
        -75.701551,
        "Wikipedia: Dow's Lake",
    ),
    Place(
        "Ottawa Macdonald–Cartier International Airport",
        "airport",
        45.3225,
        -75.66722222,
        "Wikipedia: Ottawa Macdonald–Cartier International Airport",
    ),
)
