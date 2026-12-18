"""Plain command-line shell for the geography engine.

The CLI is intentionally thin: it parses coordinates, calls one pure engine
function, and prints the result. It has no interactive state and no styling.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any, Literal

from . import core
from .errors import GeoError, InvalidCoordinateError, InvalidParameterError
from .places import OTTAWA_PLACES, Place, PlaceDistance

_DESCRIPTION = (
    "Pure spherical geography math and coordinate conversion. Coordinates are "
    "decimal 'latitude,longitude' pairs; distances and radii are metres. Use "
    "--json for machine-readable output."
)


def _build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="print the result as JSON",
    )

    parser = argparse.ArgumentParser(prog="jarvis-geo", description=_DESCRIPTION)
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="print the result as JSON (accepted before or after the command)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    distance = subparsers.add_parser(
        "distance",
        parents=[common],
        help="Great-circle distance in metres between two coordinates",
    )
    distance.add_argument("start", metavar="LAT,LON", help="start coordinate")
    distance.add_argument("end", metavar="LAT,LON", help="end coordinate")

    bearing = subparsers.add_parser(
        "bearing",
        parents=[common],
        help="Initial great-circle bearing in degrees (0=N, 90=E)",
    )
    bearing.add_argument("start", metavar="LAT,LON", help="start coordinate")
    bearing.add_argument("end", metavar="LAT,LON", help="end coordinate")

    midpoint = subparsers.add_parser(
        "midpoint",
        parents=[common],
        help="Spherical midpoint of two coordinates",
    )
    midpoint.add_argument("start", metavar="LAT,LON", help="start coordinate")
    midpoint.add_argument("end", metavar="LAT,LON", help="end coordinate")

    destination = subparsers.add_parser(
        "destination",
        parents=[common],
        help="Point reached from a start, bearing, and distance in metres",
    )
    destination.add_argument("start", metavar="LAT,LON", help="start coordinate")
    destination.add_argument("bearing", type=float, metavar="DEGREES", help="bearing clockwise from north")
    destination.add_argument("distance", type=float, metavar="METRES", help="distance in metres")

    bbox = subparsers.add_parser(
        "bbox",
        parents=[common],
        help="Bounding box for a centre and radius in metres",
    )
    bbox.add_argument("center", metavar="LAT,LON", help="centre coordinate")
    bbox.add_argument("radius", type=float, metavar="METRES", help="radius in metres")

    bbox_points = subparsers.add_parser(
        "bbox-points",
        parents=[common],
        help="Smallest bounding box containing all given coordinates",
    )
    bbox_points.add_argument("points", nargs="+", metavar="LAT,LON", help="coordinates")

    bbox_contains = subparsers.add_parser(
        "bbox-contains",
        parents=[common],
        help="Check whether a coordinate is inside a bounding box",
    )
    bbox_contains.add_argument(
        "box",
        metavar="SOUTH,WEST,NORTH,EAST",
        help="box bounds separated by commas",
    )
    bbox_contains.add_argument("point", metavar="LAT,LON", help="coordinate to check")

    within = subparsers.add_parser(
        "within",
        parents=[common],
        help="Check whether a point is within a radius of a centre",
    )
    within.add_argument("point", metavar="LAT,LON", help="point to check")
    within.add_argument("center", metavar="LAT,LON", help="centre coordinate")
    within.add_argument("radius", type=float, metavar="METRES", help="radius in metres")

    to_dms = subparsers.add_parser(
        "to-dms",
        parents=[common],
        help="Convert decimal latitude and longitude to DMS",
    )
    to_dms.add_argument("latitude", type=float, metavar="LAT", help="latitude in decimal degrees")
    to_dms.add_argument("longitude", type=float, metavar="LON", help="longitude in decimal degrees")
    to_dms.add_argument(
        "--precision",
        type=int,
        default=4,
        metavar="N",
        help="seconds decimal places from 0 to 12 (default 4)",
    )

    from_dms = subparsers.add_parser(
        "from-dms",
        parents=[common],
        help="Convert DMS latitude and longitude parts to decimal degrees",
    )
    from_dms.add_argument("latitude_degrees", type=int, metavar="LAT_DEG")
    from_dms.add_argument("latitude_minutes", type=int, metavar="LAT_MIN")
    from_dms.add_argument("latitude_seconds", type=float, metavar="LAT_SEC")
    from_dms.add_argument("latitude_hemisphere", metavar="LAT_HEMI", help="N or S")
    from_dms.add_argument("longitude_degrees", type=int, metavar="LON_DEG")
    from_dms.add_argument("longitude_minutes", type=int, metavar="LON_MIN")
    from_dms.add_argument("longitude_seconds", type=float, metavar="LON_SEC")
    from_dms.add_argument("longitude_hemisphere", metavar="LON_HEMI", help="E or W")

    subparsers.add_parser(
        "places",
        parents=[common],
        help="List the sample Ottawa places",
    )

    near = subparsers.add_parser(
        "near",
        parents=[common],
        help="List sample Ottawa places within a radius, nearest first",
    )
    near.add_argument("center", metavar="LAT,LON", help="centre coordinate")
    near.add_argument("radius", type=float, metavar="METRES", help="radius in metres")

    return parser


def _parse_coordinate(raw: str) -> tuple[float, float]:
    if not isinstance(raw, str):
        raise TypeError("coordinate must be text formatted as 'latitude,longitude'")
    parts = raw.split(",")
    if len(parts) != 2:
        raise InvalidCoordinateError(
            f"invalid coordinate {raw!r}: expected 'latitude,longitude'"
        )
    try:
        latitude = float(parts[0].strip())
        longitude = float(parts[1].strip())
    except ValueError as exc:
        raise InvalidCoordinateError(
            f"invalid coordinate {raw!r}: expected two numbers"
        ) from exc
    return (latitude, longitude)


def _parse_box(raw: str) -> core.BoundingBox:
    if not isinstance(raw, str):
        raise TypeError("box must be text formatted as 'south,west,north,east'")
    parts = raw.split(",")
    if len(parts) != 4:
        raise InvalidCoordinateError(
            f"invalid bounding box {raw!r}: expected 'south,west,north,east'"
        )
    try:
        south, west, north, east = (float(part.strip()) for part in parts)
    except ValueError as exc:
        raise InvalidCoordinateError(
            f"invalid bounding box {raw!r}: expected four numbers"
        ) from exc
    return core.BoundingBox(south, west, north, east)


def _hemisphere_sign(hemisphere: str, axis: str) -> int:
    value = hemisphere.strip().upper()
    if axis == "latitude":
        if value == "N":
            return 1
        if value == "S":
            return -1
        raise InvalidParameterError("latitude hemisphere must be N or S")
    if value == "E":
        return 1
    if value == "W":
        return -1
    raise InvalidParameterError("longitude hemisphere must be E or W")


def _format_number(value: float | int) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return repr(float(value))


def _coordinate_text(coordinate: tuple[float, float]) -> str:
    return f"{_format_number(coordinate[0])} {_format_number(coordinate[1])}"


def _box_text(box: core.BoundingBox) -> str:
    return " ".join(
        _format_number(value) for value in (box.south, box.west, box.north, box.east)
    )


def _place_payload(place: Place) -> dict[str, Any]:
    return {
        "name": place.name,
        "category": place.category,
        "latitude": place.latitude,
        "longitude": place.longitude,
        "source": place.source,
    }


def _place_distance_payload(item: PlaceDistance) -> dict[str, Any]:
    return {
        "name": item.place.name,
        "category": item.place.category,
        "latitude": item.place.latitude,
        "longitude": item.place.longitude,
        "distance_m": item.distance_m,
        "source": item.place.source,
    }


def _dms_payload(
    dms: core.DMS,
    *,
    axis: Literal["lat", "lon"],
    precision: int,
) -> dict[str, Any]:
    return {
        "degrees": dms.degrees,
        "minutes": dms.minutes,
        "seconds": dms.seconds,
        "sign": dms.sign,
        "hemisphere": (
            dms.hemisphere_latitude if axis == "lat" else dms.hemisphere_longitude
        ),
        "formatted": core.format_dms(dms, axis=axis, precision=precision),
    }


def _jsonable(result: Any) -> Any:
    if isinstance(result, core.BoundingBox):
        return {
            "south": result.south,
            "west": result.west,
            "north": result.north,
            "east": result.east,
            "crosses_antimeridian": result.crosses_antimeridian,
            "longitude_span": result.longitude_span,
        }
    if isinstance(result, core.DMSCoordinate):
        return {
            "latitude": _dms_payload(result.latitude, axis="lat", precision=4),
            "longitude": _dms_payload(result.longitude, axis="lon", precision=4),
        }
    if isinstance(result, core.DMS):
        return {
            "degrees": result.degrees,
            "minutes": result.minutes,
            "seconds": result.seconds,
            "sign": result.sign,
        }
    if isinstance(result, Place):
        return _place_payload(result)
    if isinstance(result, PlaceDistance):
        return _place_distance_payload(result)
    if isinstance(result, tuple):
        return [_jsonable(item) for item in result]
    if isinstance(result, list):
        return [_jsonable(item) for item in result]
    if isinstance(result, bool):
        return result
    if isinstance(result, int):
        return result
    if isinstance(result, float):
        return result
    if isinstance(result, str):
        return result
    raise TypeError(f"cannot serialize result of type {type(result).__name__}")


def _emit(result: Any, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(_jsonable(result), ensure_ascii=False))
        return
    if isinstance(result, bool):
        print("true" if result else "false")
        return
    if isinstance(result, core.BoundingBox):
        print(_box_text(result))
        return
    if isinstance(result, tuple) and len(result) == 2 and all(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        for value in result
    ):
        print(_coordinate_text(result))
        return
    if isinstance(result, tuple) and result and isinstance(result[0], Place):
        for place in result:
            print(
                f"{place.name}\t{_format_number(place.latitude)}\t"
                f"{_format_number(place.longitude)}\t{place.category}"
            )
        return
    if isinstance(result, tuple) and result and isinstance(result[0], PlaceDistance):
        for item in result:
            print(
                f"{_format_number(item.distance_m)}\t"
                f"{_format_number(item.place.latitude)}\t"
                f"{_format_number(item.place.longitude)}\t{item.place.name}"
            )
        return
    if isinstance(result, tuple) and not result:
        return
    if isinstance(result, (int, float)) and not isinstance(result, bool):
        print(_format_number(result))
        return
    if isinstance(result, str):
        print(result)
        return
    raise TypeError(f"cannot display result of type {type(result).__name__}")


def _dispatch(args: argparse.Namespace) -> Any:
    command = args.command
    if command == "distance":
        return core.haversine_distance(
            _parse_coordinate(args.start), _parse_coordinate(args.end)
        )
    if command == "bearing":
        return core.initial_bearing(
            _parse_coordinate(args.start), _parse_coordinate(args.end)
        )
    if command == "midpoint":
        return core.midpoint(
            _parse_coordinate(args.start), _parse_coordinate(args.end)
        )
    if command == "destination":
        return core.destination_point(
            _parse_coordinate(args.start), args.bearing, args.distance
        )
    if command == "bbox":
        return core.bounding_box(_parse_coordinate(args.center), args.radius)
    if command == "bbox-points":
        return core.bounding_box_for_points(
            [_parse_coordinate(point) for point in args.points]
        )
    if command == "bbox-contains":
        return core.bounding_box_contains(
            _parse_box(args.box), _parse_coordinate(args.point)
        )
    if command == "within":
        return core.point_in_radius(
            _parse_coordinate(args.point),
            _parse_coordinate(args.center),
            args.radius,
        )
    if command == "to-dms":
        return core.decimal_to_dms_coordinate(
            args.latitude, args.longitude, precision=args.precision
        )
    if command == "from-dms":
        latitude_sign = _hemisphere_sign(args.latitude_hemisphere, "latitude")
        longitude_sign = _hemisphere_sign(args.longitude_hemisphere, "longitude")
        dms_coordinate = core.DMSCoordinate(
            core.DMS(
                args.latitude_degrees,
                args.latitude_minutes,
                args.latitude_seconds,
                latitude_sign,
            ),
            core.DMS(
                args.longitude_degrees,
                args.longitude_minutes,
                args.longitude_seconds,
                longitude_sign,
            ),
        )
        return core.dms_coordinate_to_decimal(dms_coordinate)
    if command == "places":
        return OTTAWA_PLACES
    if command == "near":
        return core.places_within_radius(
            _parse_coordinate(args.center), args.radius
        )
    raise AssertionError(f"unhandled command: {command}")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code (0 success, 2 input error)."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        result = _dispatch(args)
        if args.command == "to-dms":
            formatted = core.format_dms_coordinate(result, precision=args.precision)
            if args.json:
                payload = {
                    "latitude": _dms_payload(
                        result.latitude, axis="lat", precision=args.precision
                    ),
                    "longitude": _dms_payload(
                        result.longitude, axis="lon", precision=args.precision
                    ),
                    "formatted": formatted,
                }
                print(json.dumps(payload, ensure_ascii=False))
            else:
                print(formatted)
            return 0
        _emit(result, as_json=args.json)
    except (GeoError, TypeError, OverflowError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0
