"""Jarvis Geo Engine: pure spherical geography math and coordinate conversion."""

from __future__ import annotations

from .core import (
    EARTH_RADIUS_M,
    BoundingBox,
    Coordinate,
    DMSCoordinate,
    DMS,
    bounding_box,
    bounding_box_contains,
    bounding_box_for_points,
    decimal_to_dms,
    decimal_to_dms_coordinate,
    destination_point,
    dms_coordinate_to_decimal,
    dms_to_decimal,
    format_dms,
    format_dms_coordinate,
    haversine_distance,
    initial_bearing,
    midpoint,
    normalize_longitude,
    places_within_radius,
    point_in_radius,
)
from .errors import (
    AntipodalPointsError,
    CoincidentPointsError,
    EmptyInputError,
    GeoError,
    InvalidCoordinateError,
    InvalidParameterError,
)
from .places import OTTAWA_PLACES, Place, PlaceDistance

__version__ = "0.1.0"

__all__ = [
    "AntipodalPointsError",
    "BoundingBox",
    "CoincidentPointsError",
    "Coordinate",
    "DMSCoordinate",
    "DMS",
    "EARTH_RADIUS_M",
    "EmptyInputError",
    "GeoError",
    "InvalidCoordinateError",
    "InvalidParameterError",
    "OTTAWA_PLACES",
    "Place",
    "PlaceDistance",
    "__version__",
    "bounding_box",
    "bounding_box_contains",
    "bounding_box_for_points",
    "decimal_to_dms",
    "decimal_to_dms_coordinate",
    "destination_point",
    "dms_coordinate_to_decimal",
    "dms_to_decimal",
    "format_dms",
    "format_dms_coordinate",
    "haversine_distance",
    "initial_bearing",
    "midpoint",
    "normalize_longitude",
    "places_within_radius",
    "point_in_radius",
]
