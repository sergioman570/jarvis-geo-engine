"""Domain exceptions for the geography engine.

Every engine-specific exception derives from :class:`GeoError`, which in turn
derives from ``ValueError``. Callers can catch one engine type or the standard
``ValueError``. Wrong Python types (for example a string or ``bool`` where a
number is required) raise ``TypeError`` instead.
"""

from __future__ import annotations


class GeoError(ValueError):
    """Base class for all geography-engine domain errors."""


class InvalidCoordinateError(GeoError):
    """Raised when a coordinate is malformed, non-finite, or out of range."""


class InvalidParameterError(GeoError):
    """Raised when a scalar parameter is outside its supported domain."""


class CoincidentPointsError(GeoError):
    """Raised when bearing is requested between two identical positions."""


class AntipodalPointsError(GeoError):
    """Raised when a unique midpoint does not exist for antipodal points."""


class EmptyInputError(GeoError):
    """Raised when an operation requiring a point receives an empty input."""
