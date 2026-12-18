"""Known-answer, edge-case, and contract tests for the geography engine."""

from __future__ import annotations

import math
import unittest

import jarvis_geo_engine as geo
from jarvis_geo_engine import (
    EARTH_RADIUS_M,
    OTTAWA_PLACES,
    AntipodalPointsError,
    BoundingBox,
    CoincidentPointsError,
    DMSCoordinate,
    DMS,
    EmptyInputError,
    GeoError,
    InvalidCoordinateError,
    InvalidParameterError,
    Place,
    PlaceDistance,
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

OTTAWA = (45.4215, -75.6972)
TORONTO = (43.6532, -79.3832)
PARLIAMENT_HILL = (45.42472222, -75.69944444)
ONE_DEGREE_METRES = 111195.07973436874


class GeoTestCase(unittest.TestCase):
    def assertCoordinateAlmostEqual(
        self,
        first: tuple[float, float],
        second: tuple[float, float],
        places: int = 9,
    ) -> None:
        self.assertEqual(len(first), 2)
        self.assertEqual(len(second), 2)
        self.assertAlmostEqual(first[0], second[0], places=places)
        self.assertAlmostEqual(first[1], second[1], places=places)


class TestNormalizeLongitudeAndValidation(GeoTestCase):
    def test_normalize_wraps_into_half_open_range(self) -> None:
        cases = (
            (-181.0, 179.0),
            (181.0, -179.0),
            (540.0, -180.0),
            (-540.0, -180.0),
            (-180.0, -180.0),
            (180.0, -180.0),
            (360.0, 0.0),
            (720.5, 0.5),
            (0.0, 0.0),
        )
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertAlmostEqual(
                    normalize_longitude(value), expected, places=12
                )

    def test_normalize_does_not_produce_negative_zero(self) -> None:
        result = normalize_longitude(-0.0)
        self.assertEqual(result, 0.0)
        self.assertEqual(math.copysign(1.0, result), 1.0)

    def test_normalize_rejects_bad_inputs(self) -> None:
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(InvalidParameterError):
                    normalize_longitude(value)
        for value in (True, "180", None):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    normalize_longitude(value)  # type: ignore[arg-type]

    def test_coordinate_validation_ranges_and_nonfinite_values(self) -> None:
        invalid = (
            (90.0001, 0.0),
            (-90.0001, 0.0),
            (0.0, 180.0001),
            (0.0, -180.0001),
            (math.nan, 0.0),
            (0.0, math.inf),
            (0.0, -math.inf),
        )
        for coordinate in invalid:
            with self.subTest(coordinate=coordinate):
                with self.assertRaises(InvalidCoordinateError):
                    haversine_distance(coordinate, (0.0, 0.0))

    def test_coordinate_validation_types(self) -> None:
        invalid = (
            "45,0",
            (45.0,),
            (45.0, 0.0, 1.0),
            (True, 0.0),
            (45.0, False),
            (45.0, "0"),
            None,
            {45.0: 0.0},
        )
        for coordinate in invalid:
            with self.subTest(coordinate=coordinate):
                with self.assertRaises(TypeError):
                    haversine_distance(coordinate, (0.0, 0.0))  # type: ignore[arg-type]

    def test_boundary_coordinates_are_accepted(self) -> None:
        self.assertEqual(haversine_distance((90.0, 0.0), (90.0, 135.0)), 0.0)
        self.assertEqual(haversine_distance((-90.0, 0.0), (-90.0, -120.0)), 0.0)
        self.assertEqual(haversine_distance((0.0, -180.0), (0.0, 180.0)), 0.0)
        self.assertEqual(haversine_distance((0.0, 0.0), (0.0, 0.0)), 0.0)

    def test_list_coordinates_are_accepted_without_mutation(self) -> None:
        start = [0.0, 0.0]
        end = [0.0, 1.0]
        result = haversine_distance(start, end)  # type: ignore[arg-type]
        self.assertAlmostEqual(result, ONE_DEGREE_METRES, delta=1e-6)
        self.assertEqual(start, [0.0, 0.0])
        self.assertEqual(end, [0.0, 1.0])


class TestHaversineDistance(GeoTestCase):
    def test_one_degree_along_equator(self) -> None:
        self.assertAlmostEqual(
            haversine_distance((0.0, 0.0), (0.0, 1.0)),
            ONE_DEGREE_METRES,
            delta=1e-6,
        )
        self.assertAlmostEqual(
            haversine_distance((0.0, 0.0), (1.0, 0.0)),
            ONE_DEGREE_METRES,
            delta=1e-6,
        )

    def test_ottawa_toronto_known_answer_within_stated_tolerance(self) -> None:
        # Spherical reference: 352,096.65 m. The test allows a 500 m tolerance
        # around that reference. WGS84 ellipsoidal reference is about 352,697 m;
        # the 600 m difference is the documented ~0.17% spherical-model gap.
        distance = haversine_distance(OTTAWA, TORONTO)
        self.assertAlmostEqual(distance, 352_096.65, delta=500.0)
        self.assertGreater(distance, 350_000.0)
        self.assertLess(distance, 355_000.0)

    def test_zero_distance_and_symmetry(self) -> None:
        self.assertEqual(haversine_distance(OTTAWA, OTTAWA), 0.0)
        self.assertEqual(haversine_distance((90.0, 0.0), (90.0, 120.0)), 0.0)
        pairs = (
            (OTTAWA, TORONTO),
            ((0.0, 179.0), (0.0, -179.0)),
            ((35.0, 45.0), (35.0, 135.0)),
            ((89.0, -10.0), (-89.0, 170.0)),
        )
        for start, end in pairs:
            with self.subTest(start=start, end=end):
                forward = haversine_distance(start, end)
                reverse = haversine_distance(end, start)
                self.assertAlmostEqual(forward, reverse, delta=1e-9)

    def test_antipodal_points_are_half_circumference(self) -> None:
        expected = math.pi * EARTH_RADIUS_M
        self.assertAlmostEqual(
            haversine_distance((0.0, 0.0), (0.0, 180.0)),
            expected,
            delta=1e-6,
        )
        self.assertAlmostEqual(
            haversine_distance((45.0, 10.0), (-45.0, -170.0)),
            expected,
            delta=1e-6,
        )

    def test_cross_antimeridian_uses_short_path(self) -> None:
        distance = haversine_distance((0.0, 179.0), (0.0, -179.0))
        self.assertAlmostEqual(
            distance, 2.0 * ONE_DEGREE_METRES, delta=1e-6
        )

    def test_custom_earth_radius_scales_linearly(self) -> None:
        unit_sphere = haversine_distance(
            (0.0, 0.0), (0.0, 1.0), earth_radius=1.0
        )
        self.assertAlmostEqual(unit_sphere, math.radians(1.0), places=15)
        self.assertAlmostEqual(
            haversine_distance(
                (0.0, 0.0), (0.0, 1.0), earth_radius=2.0 * EARTH_RADIUS_M
            ),
            2.0 * ONE_DEGREE_METRES,
            delta=1e-6,
        )

    def test_small_distance_is_well_conditioned(self) -> None:
        separation = 1e-7
        expected = EARTH_RADIUS_M * math.radians(separation)
        actual = haversine_distance((0.0, 0.0), (0.0, separation))
        self.assertAlmostEqual(actual, expected, delta=expected * 1e-9)

    def test_radius_validation(self) -> None:
        for radius in (0.0, -1.0, math.nan, math.inf, -math.inf):
            with self.subTest(radius=radius):
                with self.assertRaises(InvalidParameterError):
                    haversine_distance(
                        (0.0, 0.0), (1.0, 0.0), earth_radius=radius
                    )
        for radius in (True, "6371000", None):
            with self.subTest(radius=radius):
                with self.assertRaises(TypeError):
                    haversine_distance(
                        (0.0, 0.0), (1.0, 0.0), earth_radius=radius  # type: ignore[arg-type]
                    )

    def test_overflow_raises_instead_of_infinity(self) -> None:
        with self.assertRaises(OverflowError):
            haversine_distance(
                (0.0, 0.0), (0.0, 180.0), earth_radius=1e308
            )


class TestInitialBearing(GeoTestCase):
    def test_cardinal_bearings(self) -> None:
        origin = (0.0, 0.0)
        cases = (
            ((1.0, 0.0), 0.0),
            ((0.0, 1.0), 90.0),
            ((-1.0, 0.0), 180.0),
            ((0.0, -1.0), 270.0),
        )
        for destination, expected in cases:
            with self.subTest(destination=destination):
                self.assertAlmostEqual(
                    initial_bearing(origin, destination), expected, places=9
                )

    def test_bearing_quadrants(self) -> None:
        origin = (0.0, 0.0)
        quadrants = (
            ((1.0, 1.0), 0.0, 90.0),
            ((-1.0, 1.0), 90.0, 180.0),
            ((-1.0, -1.0), 180.0, 270.0),
            ((1.0, -1.0), 270.0, 360.0),
        )
        for destination, lower, upper in quadrants:
            with self.subTest(destination=destination):
                bearing = initial_bearing(origin, destination)
                self.assertGreaterEqual(bearing, 0.0)
                self.assertLess(bearing, 360.0)
                self.assertGreater(bearing, lower)
                self.assertLess(bearing, upper)

    def test_bearing_from_north_pole_points_south(self) -> None:
        self.assertAlmostEqual(
            initial_bearing((90.0, 0.0), (0.0, 0.0)), 180.0, places=9
        )

    def test_ottawa_to_toronto_is_southwest(self) -> None:
        bearing = initial_bearing(OTTAWA, TORONTO)
        self.assertGreater(bearing, 180.0)
        self.assertLess(bearing, 270.0)
        self.assertAlmostEqual(bearing, 237.3613, delta=0.01)

    def test_coincident_points_have_no_bearing(self) -> None:
        cases = (
            (OTTAWA, OTTAWA),
            ((90.0, 0.0), (90.0, 120.0)),
            ((-90.0, 10.0), (-90.0, -70.0)),
            ((0.0, 180.0), (0.0, -180.0)),
        )
        for start, end in cases:
            with self.subTest(start=start, end=end):
                with self.assertRaises(CoincidentPointsError):
                    initial_bearing(start, end)

    def test_bearing_never_returns_360(self) -> None:
        bearing = initial_bearing((0.0, 0.0), (0.0, 1e-12))
        self.assertGreaterEqual(bearing, 0.0)
        self.assertLess(bearing, 360.0)


class TestMidpoint(GeoTestCase):
    def test_midpoint_on_equator_and_meridian(self) -> None:
        self.assertCoordinateAlmostEqual(
            midpoint((0.0, 0.0), (0.0, 10.0)), (0.0, 5.0), places=12
        )
        self.assertCoordinateAlmostEqual(
            midpoint((0.0, 0.0), (10.0, 0.0)), (5.0, 0.0), places=12
        )

    def test_midpoint_across_antimeridian(self) -> None:
        self.assertCoordinateAlmostEqual(
            midpoint((0.0, -170.0), (0.0, 170.0)), (0.0, -180.0), places=9
        )

    def test_midpoint_of_high_latitude_great_circle(self) -> None:
        result = midpoint((35.0, 45.0), (35.0, 135.0))
        self.assertGreater(result[0], 44.0)
        self.assertLess(result[0], 45.5)
        self.assertAlmostEqual(result[1], 90.0, places=9)

    def test_midpoint_is_equidistant_and_opposite_bearings(self) -> None:
        total = haversine_distance(OTTAWA, TORONTO)
        middle = midpoint(OTTAWA, TORONTO)
        first_leg = haversine_distance(OTTAWA, middle)
        second_leg = haversine_distance(middle, TORONTO)
        self.assertAlmostEqual(first_leg, total / 2.0, delta=1e-5)
        self.assertAlmostEqual(second_leg, total / 2.0, delta=1e-5)
        b1 = initial_bearing(middle, OTTAWA)
        b2 = initial_bearing(middle, TORONTO)
        difference = (b2 - b1) % 360.0
        self.assertAlmostEqual(difference, 180.0, delta=1e-7)

    def test_midpoint_is_symmetric(self) -> None:
        pairs = (
            (OTTAWA, TORONTO),
            ((0.0, -170.0), (0.0, 170.0)),
            ((10.0, 20.0), (-15.0, 30.0)),
        )
        for first, second in pairs:
            with self.subTest(first=first, second=second):
                self.assertCoordinateAlmostEqual(
                    midpoint(first, second), midpoint(second, first), places=9
                )

    def test_midpoint_of_identical_positions(self) -> None:
        self.assertCoordinateAlmostEqual(
            midpoint((0.0, 180.0), (0.0, -180.0)), (0.0, -180.0)
        )
        self.assertCoordinateAlmostEqual(
            midpoint((90.0, 0.0), (90.0, 120.0)), (90.0, 0.0)
        )

    def test_midpoint_of_antipodal_points_is_ambiguous(self) -> None:
        cases = (
            ((0.0, 0.0), (0.0, 180.0)),
            ((45.0, 10.0), (-45.0, -170.0)),
            ((90.0, 0.0), (-90.0, 0.0)),
        )
        for start, end in cases:
            with self.subTest(start=start, end=end):
                with self.assertRaises(AntipodalPointsError):
                    midpoint(start, end)


class TestDestinationPoint(GeoTestCase):
    def test_cardinal_destinations_on_equator(self) -> None:
        distance = EARTH_RADIUS_M * math.radians(1.0)
        cases = (
            (0.0, (1.0, 0.0)),
            (90.0, (0.0, 1.0)),
            (180.0, (-1.0, 0.0)),
            (270.0, (0.0, -1.0)),
        )
        for bearing, expected in cases:
            with self.subTest(bearing=bearing):
                self.assertCoordinateAlmostEqual(
                    destination_point((0.0, 0.0), bearing, distance),
                    expected,
                    places=12,
                )

    def test_destination_crosses_antimeridian(self) -> None:
        two_degrees = EARTH_RADIUS_M * math.radians(2.0)
        east = destination_point((0.0, 179.0), 90.0, two_degrees)
        west = destination_point((0.0, -179.0), 270.0, two_degrees)
        self.assertCoordinateAlmostEqual(east, (0.0, -179.0), places=12)
        self.assertCoordinateAlmostEqual(west, (0.0, 179.0), places=12)

    def test_bearing_is_normalized(self) -> None:
        distance = EARTH_RADIUS_M * math.radians(1.0)
        self.assertCoordinateAlmostEqual(
            destination_point((0.0, 0.0), -90.0, distance),
            destination_point((0.0, 0.0), 270.0, distance),
            places=12,
        )
        self.assertCoordinateAlmostEqual(
            destination_point((0.0, 0.0), 450.0, distance),
            destination_point((0.0, 0.0), 90.0, distance),
            places=12,
        )

    def test_zero_distance_returns_normalized_start(self) -> None:
        self.assertCoordinateAlmostEqual(
            destination_point((45.0, 180.0), 123.0, 0.0), (45.0, -180.0)
        )
        self.assertCoordinateAlmostEqual(
            destination_point(OTTAWA, 0.0, 0.0), OTTAWA
        )

    def test_distance_and_bearing_round_trip(self) -> None:
        start = (45.42, -75.70)
        for bearing in (0.0, 45.5, 123.4, 270.0, 359.0):
            for distance in (10.0, 1_000.0, 50_000.0):
                with self.subTest(bearing=bearing, distance=distance):
                    destination = destination_point(start, bearing, distance)
                    measured_distance = haversine_distance(start, destination)
                    self.assertAlmostEqual(
                        measured_distance, distance, delta=1e-5
                    )
                    measured_bearing = initial_bearing(start, destination)
                    difference = (
                        measured_bearing - (bearing % 360.0) + 180.0
                    ) % 360.0 - 180.0
                    self.assertAlmostEqual(difference, 0.0, delta=1e-6)

    def test_destination_past_north_pole_flips_longitude(self) -> None:
        two_degrees = EARTH_RADIUS_M * math.radians(2.0)
        result = destination_point((89.0, 0.0), 0.0, two_degrees)
        self.assertAlmostEqual(result[0], 89.0, places=9)
        self.assertAlmostEqual(abs(result[1]), 180.0, places=9)
        self.assertAlmostEqual(
            haversine_distance((89.0, 0.0), result),
            two_degrees,
            delta=1e-5,
        )

    def test_destination_from_pole_has_correct_distance(self) -> None:
        result = destination_point((90.0, 0.0), 180.0, 1_000.0)
        self.assertAlmostEqual(
            haversine_distance((90.0, 0.0), result), 1_000.0, delta=1e-5
        )
        self.assertLess(result[0], 90.0)

    def test_destination_invalid_inputs(self) -> None:
        with self.assertRaises(InvalidParameterError):
            destination_point((0.0, 0.0), 0.0, -1.0)
        with self.assertRaises(InvalidParameterError):
            destination_point((0.0, 0.0), math.nan, 100.0)
        with self.assertRaises(InvalidParameterError):
            destination_point((0.0, 0.0), 0.0, math.inf)
        with self.assertRaises(InvalidParameterError):
            destination_point((0.0, 0.0), 0.0, 100.0, earth_radius=0.0)
        with self.assertRaises(InvalidCoordinateError):
            destination_point((91.0, 0.0), 0.0, 100.0)
        with self.assertRaises(TypeError):
            destination_point((0.0, 0.0), True, 100.0)  # type: ignore[arg-type]

    def test_destination_overflow_raises(self) -> None:
        with self.assertRaises(OverflowError):
            destination_point((0.0, 0.0), 0.0, 1e308, earth_radius=1e-308)


class TestBoundingBoxes(GeoTestCase):
    def test_zero_radius_box_is_a_point(self) -> None:
        box = bounding_box((45.0, -75.0), 0.0)
        self.assertEqual(box, BoundingBox(45.0, -75.0, 45.0, -75.0))
        self.assertFalse(box.crosses_antimeridian)
        self.assertEqual(box.longitude_span, 0.0)
        self.assertTrue(bounding_box_contains(box, (45.0, -75.0)))

    def test_one_degree_cap_at_equator(self) -> None:
        radius = EARTH_RADIUS_M * math.radians(1.0)
        box = bounding_box((0.0, 0.0), radius)
        self.assertAlmostEqual(box.south, -1.0, places=9)
        self.assertAlmostEqual(box.north, 1.0, places=9)
        self.assertAlmostEqual(box.west, -1.0, places=9)
        self.assertAlmostEqual(box.east, 1.0, places=9)
        self.assertAlmostEqual(box.longitude_span, 2.0, places=9)
        self.assertFalse(box.crosses_antimeridian)

    def test_mid_latitude_box_shrinks_longitude_extent(self) -> None:
        box = bounding_box((45.0, -75.0), 1_000.0)
        latitude_delta = math.degrees(1_000.0 / EARTH_RADIUS_M)
        longitude_delta = math.degrees(
            math.asin(math.sin(1_000.0 / EARTH_RADIUS_M) / math.cos(math.radians(45.0)))
        )
        self.assertAlmostEqual(box.north - 45.0, latitude_delta, delta=1e-9)
        self.assertAlmostEqual(45.0 - box.south, latitude_delta, delta=1e-9)
        self.assertAlmostEqual(box.west, -75.0 - longitude_delta, delta=1e-9)
        self.assertAlmostEqual(box.east, -75.0 + longitude_delta, delta=1e-9)
        self.assertGreater(box.east - box.west, box.north - box.south)
        self.assertFalse(box.crosses_antimeridian)

    def test_box_contains_cardinal_points_near_the_cap_edge(self) -> None:
        center = (45.0, -75.0)
        radius = 5_000.0
        box = bounding_box(center, radius)
        for bearing in range(0, 360, 45):
            with self.subTest(bearing=bearing):
                point = destination_point(center, float(bearing), radius * 0.999)
                self.assertTrue(bounding_box_contains(box, point))
                self.assertTrue(point_in_radius(point, center, radius))
        outside_north = destination_point(center, 0.0, radius * 1.001)
        self.assertFalse(bounding_box_contains(box, outside_north))

    def test_antimeridian_box_wraps(self) -> None:
        box = bounding_box((0.0, 179.0), 300_000.0)
        self.assertTrue(box.crosses_antimeridian)
        self.assertGreater(box.west, 0.0)
        self.assertLess(box.east, 0.0)
        expected_span = 2.0 * math.degrees(
            math.asin(math.sin(300_000.0 / EARTH_RADIUS_M))
        )
        self.assertAlmostEqual(box.longitude_span, expected_span, delta=1e-9)
        self.assertTrue(bounding_box_contains(box, (0.0, 179.0)))
        self.assertTrue(bounding_box_contains(box, (0.0, -179.0)))
        self.assertTrue(bounding_box_contains(box, (0.0, 180.0)))
        self.assertFalse(bounding_box_contains(box, (0.0, 0.0)))

    def test_polar_cap_spans_all_longitudes(self) -> None:
        box = bounding_box((89.0, 10.0), 300_000.0)
        self.assertEqual(box.north, 90.0)
        self.assertEqual(box.west, -180.0)
        self.assertEqual(box.east, 180.0)
        self.assertFalse(box.crosses_antimeridian)
        self.assertEqual(box.longitude_span, 360.0)
        self.assertTrue(bounding_box_contains(box, (90.0, 123.0)))
        self.assertTrue(bounding_box_contains(box, (90.0, -45.0)))
        self.assertLess(box.south, 89.0)

    def test_half_circumference_radius_covers_world(self) -> None:
        box = bounding_box((45.0, -75.0), math.pi * EARTH_RADIUS_M)
        self.assertEqual(box, BoundingBox(-90.0, -180.0, 90.0, 180.0))
        self.assertEqual(box.longitude_span, 360.0)
        self.assertTrue(bounding_box_contains(box, (-90.0, 0.0)))
        self.assertTrue(bounding_box_contains(box, (90.0, 179.0)))

    def test_bounding_box_validation(self) -> None:
        cases = (
            (10.0, 0.0, 5.0, 1.0),
            (91.0, 0.0, 92.0, 1.0),
            (-91.0, 0.0, 0.0, 1.0),
            (0.0, 181.0, 1.0, 1.0),
            (0.0, 0.0, 1.0, -181.0),
            (math.nan, 0.0, 1.0, 1.0),
        )
        for values in cases:
            with self.subTest(values=values):
                with self.assertRaises(InvalidCoordinateError):
                    BoundingBox(*values)
        with self.assertRaises(InvalidParameterError):
            bounding_box((0.0, 0.0), -1.0)
        with self.assertRaises(InvalidParameterError):
            bounding_box((0.0, 0.0), math.nan)
        with self.assertRaises(InvalidParameterError):
            bounding_box((0.0, 0.0), 1_000.0, earth_radius=0.0)
        with self.assertRaises(TypeError):
            bounding_box((0.0, 0.0), True)  # type: ignore[arg-type]

    def test_bounding_box_contains_wrap_and_validation(self) -> None:
        box = BoundingBox(-10.0, 170.0, 10.0, -170.0)
        self.assertTrue(box.crosses_antimeridian)
        self.assertEqual(box.longitude_span, 20.0)
        self.assertTrue(bounding_box_contains(box, (0.0, 175.0)))
        self.assertTrue(bounding_box_contains(box, (0.0, -175.0)))
        self.assertTrue(bounding_box_contains(box, (0.0, 180.0)))
        self.assertFalse(bounding_box_contains(box, (0.0, 169.9)))
        self.assertFalse(bounding_box_contains(box, (0.0, -169.9)))
        self.assertFalse(bounding_box_contains(box, (10.1, 175.0)))
        with self.assertRaises(TypeError):
            bounding_box_contains((0.0, 0.0, 1.0, 1.0), (0.0, 0.0))  # type: ignore[arg-type]
        with self.assertRaises(InvalidCoordinateError):
            bounding_box_contains(box, (91.0, 175.0))

    def test_bounding_box_for_points_single_point_and_generator(self) -> None:
        box = bounding_box_for_points([(0.0, 180.0)])
        self.assertEqual(box, BoundingBox(0.0, -180.0, 0.0, -180.0))
        points = [(0.0, 0.0), (1.0, 1.0)]
        generated = bounding_box_for_points(point for point in points)
        self.assertEqual(generated, BoundingBox(0.0, 0.0, 1.0, 1.0))
        self.assertEqual(points, [(0.0, 0.0), (1.0, 1.0)])

    def test_bounding_box_for_points_antimeridian_cluster(self) -> None:
        points = [(0.0, 179.5), (0.0, -179.5), (0.0, 179.8)]
        box = bounding_box_for_points(points)
        self.assertTrue(box.crosses_antimeridian)
        self.assertAlmostEqual(box.longitude_span, 1.0, places=9)
        self.assertAlmostEqual(box.west, 179.5, places=9)
        self.assertAlmostEqual(box.east, -179.5, places=9)
        for point in points:
            with self.subTest(point=point):
                self.assertTrue(bounding_box_contains(box, point))
        self.assertFalse(bounding_box_contains(box, (0.0, 0.0)))

    def test_bounding_box_for_points_uses_minimal_longitude_arc(self) -> None:
        box = bounding_box_for_points([(0.0, -170.0), (0.0, 0.0), (0.0, 170.0)])
        self.assertTrue(box.crosses_antimeridian)
        self.assertAlmostEqual(box.longitude_span, 190.0, places=9)
        self.assertTrue(bounding_box_contains(box, (0.0, 100.0)))
        self.assertFalse(bounding_box_contains(box, (0.0, -100.0)))

    def test_bounding_box_for_points_tie_is_deterministic(self) -> None:
        box = bounding_box_for_points([(0.0, -180.0), (0.0, 0.0)])
        self.assertEqual(box, BoundingBox(0.0, -180.0, 0.0, 0.0))
        self.assertEqual(box.longitude_span, 180.0)
        self.assertFalse(box.crosses_antimeridian)

    def test_bounding_box_for_ottawa_places(self) -> None:
        box = bounding_box_for_points(place.coordinate for place in OTTAWA_PLACES)
        self.assertAlmostEqual(box.south, 45.3225, places=9)
        self.assertAlmostEqual(box.north, 45.443671, places=9)
        self.assertAlmostEqual(box.west, -75.71722222, places=9)
        self.assertAlmostEqual(box.east, -75.66722222, places=9)
        self.assertFalse(box.crosses_antimeridian)
        for place in OTTAWA_PLACES:
            with self.subTest(place=place.name):
                self.assertTrue(bounding_box_contains(box, place.coordinate))

    def test_bounding_box_for_points_empty_and_errors(self) -> None:
        with self.assertRaises(EmptyInputError):
            bounding_box_for_points([])
        with self.assertRaises(EmptyInputError):
            bounding_box_for_points(iter(()))
        with self.assertRaises(TypeError):
            bounding_box_for_points("45,0")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            bounding_box_for_points(None)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            bounding_box_for_points(["45,0"])  # type: ignore[list-item]
        with self.assertRaises(InvalidCoordinateError):
            bounding_box_for_points([(91.0, 0.0)])


class TestPointInRadius(GeoTestCase):
    def test_center_is_always_within_radius(self) -> None:
        self.assertTrue(point_in_radius(OTTAWA, OTTAWA, 0.0))
        self.assertFalse(point_in_radius(TORONTO, OTTAWA, 0.0))

    def test_boundary_is_inclusive(self) -> None:
        point = (0.0, 1.0)
        center = (0.0, 0.0)
        distance = haversine_distance(center, point)
        self.assertTrue(point_in_radius(point, center, distance))
        self.assertFalse(point_in_radius(point, center, distance - 1e-6))
        self.assertTrue(point_in_radius(point, center, distance + 1e-6))

    def test_ottawa_toronto_radius_checks(self) -> None:
        self.assertTrue(point_in_radius(TORONTO, OTTAWA, 353_000.0))
        self.assertFalse(point_in_radius(TORONTO, OTTAWA, 352_000.0))
        self.assertTrue(point_in_radius(TORONTO, OTTAWA, 352_100.0))
        self.assertTrue(point_in_radius(OTTAWA, TORONTO, 353_000.0))

    def test_antipodal_boundary(self) -> None:
        radius = math.pi * EARTH_RADIUS_M
        self.assertTrue(point_in_radius((0.0, 180.0), (0.0, 0.0), radius))
        self.assertFalse(point_in_radius((0.0, 180.0), (0.0, 0.0), radius - 1.0))

    def test_invalid_inputs(self) -> None:
        with self.assertRaises(InvalidParameterError):
            point_in_radius((0.0, 1.0), (0.0, 0.0), -1.0)
        with self.assertRaises(InvalidParameterError):
            point_in_radius((0.0, 1.0), (0.0, 0.0), math.nan)
        with self.assertRaises(InvalidParameterError):
            point_in_radius((0.0, 1.0), (0.0, 0.0), 1_000.0, earth_radius=0.0)
        with self.assertRaises(InvalidCoordinateError):
            point_in_radius((91.0, 1.0), (0.0, 0.0), 1_000.0)
        with self.assertRaises(TypeError):
            point_in_radius((0.0, 1.0), (0.0, 0.0), True)  # type: ignore[arg-type]


class TestDMSConversion(GeoTestCase):
    def test_known_decimal_to_dms_values(self) -> None:
        self.assertEqual(decimal_to_dms(45.5), DMS(45, 30, 0.0, 1))
        self.assertEqual(decimal_to_dms(-45.5), DMS(45, 30, 0.0, -1))
        self.assertEqual(decimal_to_dms(0.1), DMS(0, 6, 0.0, 1))
        self.assertEqual(decimal_to_dms(-0.5), DMS(0, 30, 0.0, -1))
        self.assertEqual(
            decimal_to_dms(45.42472222), DMS(45, 25, 29.0, 1)
        )
        self.assertEqual(
            decimal_to_dms(-75.69944444), DMS(75, 41, 58.0, -1)
        )
        dms = decimal_to_dms(45.4215)
        self.assertEqual((dms.degrees, dms.minutes, dms.sign), (45, 25, 1))
        self.assertAlmostEqual(dms.seconds, 17.4, places=9)

    def test_negative_zero_is_preserved(self) -> None:
        dms = decimal_to_dms(-0.0)
        self.assertEqual(dms, DMS(0, 0, 0.0, -1))
        decimal = dms_to_decimal(dms)
        self.assertEqual(decimal, 0.0)
        self.assertEqual(math.copysign(1.0, decimal), -1.0)

    def test_rounding_carries_seconds_and_minutes(self) -> None:
        self.assertEqual(
            decimal_to_dms(45.999999999, precision=3), DMS(46, 0, 0.0, 1)
        )
        self.assertEqual(
            decimal_to_dms(12.0 + 59.0 / 60.0 + 59.999 / 3600.0, precision=2),
            DMS(13, 0, 0.0, 1),
        )
        self.assertEqual(
            decimal_to_dms(1.0 + 59.0 / 60.0 + 59.999 / 3600.0, precision=2),
            DMS(2, 0, 0.0, 1),
        )
        self.assertEqual(
            decimal_to_dms(180.0), DMS(180, 0, 0.0, 1)
        )
        self.assertEqual(
            decimal_to_dms(-180.0), DMS(180, 0, 0.0, -1)
        )

    def test_dms_to_decimal_known_values(self) -> None:
        self.assertAlmostEqual(
            dms_to_decimal(DMS(45, 25, 29.0, 1)), 45.42472222222222, places=12
        )
        self.assertAlmostEqual(
            dms_to_decimal(DMS(75, 41, 58.0, -1)), -75.69944444444444, places=12
        )
        self.assertEqual(dms_to_decimal(DMS(0, 30, 0.0, -1)), -0.5)
        self.assertEqual(dms_to_decimal(DMS(180, 0, 0.0, 1)), 180.0)
        self.assertEqual(dms_to_decimal(DMS(180, 0, 0.0, -1)), -180.0)
        with self.assertRaises(TypeError):
            dms_to_decimal((45, 25, 29.0))  # type: ignore[arg-type]

    def test_decimal_dms_coordinate_round_trip_at_multiple_precisions(self) -> None:
        for precision in (0, 2, 4, 6):
            tolerance = 0.5 * (10.0 ** -precision) / 3600.0 + 1e-12
            for place in OTTAWA_PLACES:
                with self.subTest(place=place.name, precision=precision):
                    dms_coordinate = decimal_to_dms_coordinate(
                        place.latitude, place.longitude, precision=precision
                    )
                    latitude, longitude = dms_coordinate_to_decimal(dms_coordinate)
                    self.assertAlmostEqual(
                        latitude, place.latitude, delta=tolerance
                    )
                    self.assertAlmostEqual(
                        longitude, place.longitude, delta=tolerance
                    )

    def test_round_trip_boundaries_and_negative_zero(self) -> None:
        coordinates = (
            (90.0, 0.0),
            (-90.0, 0.0),
            (0.0, 180.0),
            (0.0, -180.0),
            (-0.0, -0.0001),
            (45.0000001, -75.0000001),
        )
        for coordinate in coordinates:
            with self.subTest(coordinate=coordinate):
                dms_coordinate = decimal_to_dms_coordinate(
                    coordinate[0], coordinate[1], precision=6
                )
                latitude, longitude = dms_coordinate_to_decimal(dms_coordinate)
                self.assertAlmostEqual(
                    latitude, coordinate[0], delta=0.5e-6 / 3600.0 + 1e-12
                )
                self.assertAlmostEqual(
                    longitude, coordinate[1], delta=0.5e-6 / 3600.0 + 1e-12
                )

    def test_decimal_to_dms_validation(self) -> None:
        for precision in (-1, 13, 1.5, True):
            with self.subTest(precision=precision):
                with self.assertRaises((InvalidParameterError, TypeError)):
                    decimal_to_dms(45.0, precision=precision)  # type: ignore[arg-type]
        for value in (180.0001, -180.0001, math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(InvalidParameterError):
                    decimal_to_dms(value)
        for value in ("45", None, True):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    decimal_to_dms(value)  # type: ignore[arg-type]

    def test_dms_validation(self) -> None:
        invalid_parameter_cases = (
            (-1, 0, 0.0, 1),
            (181, 0, 0.0, 1),
            (45, 60, 0.0, 1),
            (45, -1, 0.0, 1),
            (180, 1, 0.0, 1),
            (45, 0, 60.0, 1),
            (45, 0, -1.0, 1),
            (45, 0, math.nan, 1),
            (45, 0, 0.0, 0),
            (45, 0, 0.0, 2),
        )
        for arguments in invalid_parameter_cases:
            with self.subTest(arguments=arguments):
                with self.assertRaises(InvalidParameterError):
                    DMS(*arguments)  # type: ignore[arg-type]
        self.assertEqual(DMS(180, 0, 0.0), DMS(180, 0, 0.0, 1))
        type_error_cases = (
            (True, 0, 0.0, 1),
            (45.0, 0, 0.0, 1),
            (45, False, 0.0, 1),
            (45, 0.0, 0.0, 1),
            (45, 0, "0", 1),
            (45, 0, 0.0, True),
        )
        for arguments in type_error_cases:
            with self.subTest(arguments=arguments):
                with self.assertRaises(TypeError):
                    DMS(*arguments)  # type: ignore[arg-type]

    def test_dms_coordinate_validation(self) -> None:
        DMSCoordinate(DMS(90, 0, 0.0), DMS(180, 0, 0.0))
        with self.assertRaises(InvalidCoordinateError):
            DMSCoordinate(DMS(91, 0, 0.0), DMS(0, 0, 0.0))
        with self.assertRaises(InvalidCoordinateError):
            DMSCoordinate(DMS(90, 30, 0.0), DMS(0, 0, 0.0))
        with self.assertRaises(TypeError):
            DMSCoordinate((45, 0, 0.0), DMS(0, 0, 0.0))  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            DMSCoordinate(DMS(0, 0, 0.0), (75, 0, 0.0))  # type: ignore[arg-type]
        with self.assertRaises(InvalidCoordinateError):
            decimal_to_dms_coordinate(91.0, 0.0)
        with self.assertRaises(InvalidCoordinateError):
            decimal_to_dms_coordinate(0.0, 181.0)
        with self.assertRaises(TypeError):
            decimal_to_dms_coordinate(True, 0.0)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            dms_coordinate_to_decimal((45.0, -75.0))  # type: ignore[arg-type]

    def test_format_dms(self) -> None:
        self.assertEqual(
            format_dms(DMS(45, 25, 29.0, 1), axis="lat", precision=2),
            "45°25′29.00″N",
        )
        self.assertEqual(
            format_dms(DMS(75, 41, 58.0, -1), axis="lon", precision=0),
            "75°41′58″W",
        )
        self.assertEqual(
            format_dms(DMS(0, 30, 0.5, -1), axis="lat"),
            "0°30′00.5″S",
        )
        self.assertEqual(
            format_dms(DMS(45, 25, 9.5, 1), axis="lat"),
            "45°25′09.5″N",
        )
        self.assertEqual(
            format_dms(DMS(180, 0, 0.0, -1), axis="lon", precision=2),
            "180°00′00.00″W",
        )
        self.assertEqual(
            format_dms(DMS(90, 0, 0.0, 1), axis="lat", precision=0),
            "90°00′00″N",
        )
        self.assertEqual(DMS(45, 25, 29.0, 1).hemisphere_latitude, "N")
        self.assertEqual(DMS(75, 41, 58.0, -1).hemisphere_longitude, "W")
        with self.assertRaises(InvalidParameterError):
            format_dms(DMS(45, 0, 0.0, 1), axis="x")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            format_dms(DMS(45, 0, 0.0, 1), axis=1)  # type: ignore[arg-type]
        with self.assertRaises(InvalidParameterError):
            format_dms(DMS(90, 30, 0.0, 1), axis="lat")
        with self.assertRaises(InvalidParameterError):
            format_dms(DMS(45, 0, 0.0, 1), axis="lat", precision=13)
        with self.assertRaises(TypeError):
            format_dms((45, 25, 29.0), axis="lat")  # type: ignore[arg-type]

    def test_format_dms_coordinate(self) -> None:
        dms_coordinate = decimal_to_dms_coordinate(
            PARLIAMENT_HILL[0], PARLIAMENT_HILL[1], precision=2
        )
        self.assertEqual(
            format_dms_coordinate(dms_coordinate),
            "45°25′29″N, 75°41′58″W",
        )
        self.assertEqual(
            format_dms_coordinate(dms_coordinate, precision=2),
            "45°25′29.00″N, 75°41′58.00″W",
        )
        without_precision = decimal_to_dms_coordinate(
            PARLIAMENT_HILL[0], PARLIAMENT_HILL[1], precision=4
        )
        self.assertEqual(
            format_dms_coordinate(without_precision),
            "45°25′29″N, 75°41′58″W",
        )
        with self.assertRaises(TypeError):
            format_dms_coordinate(PARLIAMENT_HILL)  # type: ignore[arg-type]


class TestOttawaPlaces(GeoTestCase):
    def test_exactly_a_dozen_unique_places(self) -> None:
        self.assertEqual(len(OTTAWA_PLACES), 12)
        names = [place.name for place in OTTAWA_PLACES]
        self.assertEqual(len(set(names)), 12)
        for place in OTTAWA_PLACES:
            with self.subTest(place=place.name):
                self.assertIsInstance(place, Place)
                self.assertTrue(place.category.strip())
                self.assertTrue(place.source.strip())
                self.assertAlmostEqual(
                    haversine_distance(place.coordinate, place.coordinate), 0.0
                )

    def test_places_are_in_the_ottawa_area(self) -> None:
        for place in OTTAWA_PLACES:
            with self.subTest(place=place.name):
                self.assertGreaterEqual(place.latitude, 45.2)
                self.assertLessEqual(place.latitude, 45.5)
                self.assertGreaterEqual(place.longitude, -75.8)
                self.assertLessEqual(place.longitude, -75.6)

    def test_reference_landmarks_and_coordinates(self) -> None:
        by_name = {place.name: place for place in OTTAWA_PLACES}
        self.assertIn("Parliament Hill", by_name)
        self.assertIn("Rideau Hall", by_name)
        self.assertIn("ByWard Market", by_name)
        self.assertIn("National Gallery of Canada", by_name)
        self.assertIn("Supreme Court of Canada", by_name)
        self.assertIn("National Arts Centre", by_name)
        self.assertIn("Ottawa Macdonald–Cartier International Airport", by_name)
        parliament = by_name["Parliament Hill"]
        self.assertCoordinateAlmostEqual(
            parliament.coordinate, PARLIAMENT_HILL, places=9
        )
        supreme_court = by_name["Supreme Court of Canada"]
        self.assertCoordinateAlmostEqual(
            supreme_court.coordinate, (45.4219329, -75.7053229), places=9
        )
        airport = by_name["Ottawa Macdonald–Cartier International Airport"]
        self.assertCoordinateAlmostEqual(
            airport.coordinate, (45.3225, -75.66722222), places=9
        )

    def test_place_validation(self) -> None:
        with self.assertRaises(InvalidParameterError):
            Place("", "government", 45.0, -75.0, "source")
        with self.assertRaises(InvalidParameterError):
            Place("Name", "", 45.0, -75.0, "source")
        with self.assertRaises(InvalidParameterError):
            Place("Name", "government", 45.0, -75.0, "")
        with self.assertRaises(InvalidCoordinateError):
            Place("Name", "government", 91.0, -75.0, "source")
        with self.assertRaises(InvalidCoordinateError):
            Place("Name", "government", 45.0, 181.0, "source")
        with self.assertRaises(InvalidCoordinateError):
            Place("Name", "government", math.nan, -75.0, "source")
        with self.assertRaises(TypeError):
            Place(1, "government", 45.0, -75.0, "source")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            Place("Name", "government", True, -75.0, "source")

    def test_places_within_one_kilometre_of_parliament(self) -> None:
        matches = places_within_radius(PARLIAMENT_HILL, 1_000.0)
        names = [item.place.name for item in matches]
        self.assertEqual(
            names,
            [
                "Parliament Hill",
                "National Arts Centre",
                "National Gallery of Canada",
                "Supreme Court of Canada",
                "ByWard Market",
                "Ottawa City Hall",
            ],
        )
        self.assertEqual(matches[0].distance_m, 0.0)
        self.assertEqual(matches[0].place.name, "Parliament Hill")
        distances = [item.distance_m for item in matches]
        self.assertEqual(distances, sorted(distances))
        for item in matches:
            with self.subTest(place=item.place.name):
                self.assertLessEqual(item.distance_m, 1_000.0)
                self.assertTrue(
                    point_in_radius(
                        item.place.coordinate, PARLIAMENT_HILL, 1_000.0
                    )
                )

    def test_places_within_zero_radius_only_parliament(self) -> None:
        matches = places_within_radius(PARLIAMENT_HILL, 0.0)
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].place.name, "Parliament Hill")
        self.assertEqual(matches[0].distance_m, 0.0)

    def test_places_within_huge_radius_returns_all_sorted(self) -> None:
        matches = places_within_radius(PARLIAMENT_HILL, 1e9)
        self.assertEqual(len(matches), 12)
        distances = [item.distance_m for item in matches]
        self.assertEqual(distances, sorted(distances))
        self.assertEqual(matches[0].place.name, "Parliament Hill")
        self.assertEqual(
            matches[-1].place.name,
            "Ottawa Macdonald–Cartier International Airport",
        )

    def test_places_within_radius_custom_iterable_and_empty(self) -> None:
        subset = (OTTAWA_PLACES[0], OTTAWA_PLACES[1])
        matches = places_within_radius(
            PARLIAMENT_HILL, 3_000.0, (place for place in subset)
        )
        self.assertEqual(
            [item.place.name for item in matches],
            ["Parliament Hill", "Rideau Hall"],
        )
        self.assertEqual(places_within_radius(PARLIAMENT_HILL, 1_000.0, ()), ())
        with self.assertRaises(InvalidParameterError):
            places_within_radius(PARLIAMENT_HILL, -1.0, ())
        with self.assertRaises(InvalidParameterError):
            places_within_radius(PARLIAMENT_HILL, 1_000.0, (), earth_radius=0.0)
        with self.assertRaises(InvalidCoordinateError):
            places_within_radius((91.0, -75.0), 1_000.0)
        with self.assertRaises(TypeError):
            places_within_radius(
                PARLIAMENT_HILL, 1_000.0, [(45.0, -75.0)]  # type: ignore[list-item]
            )
        with self.assertRaises(TypeError):
            places_within_radius(PARLIAMENT_HILL, 1_000.0, "not places")  # type: ignore[arg-type]

    def test_place_distance_validation(self) -> None:
        place = OTTAWA_PLACES[0]
        item = PlaceDistance(place, 12)
        self.assertEqual(item.distance_m, 12.0)
        with self.assertRaises(InvalidParameterError):
            PlaceDistance(place, -1.0)
        with self.assertRaises(InvalidParameterError):
            PlaceDistance(place, math.nan)
        with self.assertRaises(TypeError):
            PlaceDistance(place, "12")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            PlaceDistance((45.0, -75.0), 12.0)  # type: ignore[arg-type]


class TestContractAndExports(unittest.TestCase):
    def test_public_exports_and_version(self) -> None:
        expected = {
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
        }
        self.assertTrue(expected.issubset(set(geo.__all__)))
        self.assertEqual(geo.__version__, "0.1.0")
        self.assertEqual(EARTH_RADIUS_M, 6_371_008.7714)

    def test_exception_hierarchy(self) -> None:
        for error_type in (
            InvalidCoordinateError,
            InvalidParameterError,
            CoincidentPointsError,
            AntipodalPointsError,
            EmptyInputError,
        ):
            with self.subTest(error_type=error_type.__name__):
                self.assertTrue(issubclass(error_type, GeoError))
                self.assertTrue(issubclass(error_type, ValueError))
        self.assertTrue(issubclass(GeoError, ValueError))

    def test_inputs_are_not_mutated(self) -> None:
        start = [45.0, -75.0]
        end = [46.0, -74.0]
        haversine_distance(start, end)  # type: ignore[arg-type]
        initial_bearing(start, end)  # type: ignore[arg-type]
        midpoint(start, end)  # type: ignore[arg-type]
        self.assertEqual(start, [45.0, -75.0])
        self.assertEqual(end, [46.0, -74.0])

        points = [[0.0, 179.0], [0.0, -179.0]]
        box = bounding_box_for_points(points)  # type: ignore[arg-type]
        self.assertTrue(box.crosses_antimeridian)
        self.assertEqual(points, [[0.0, 179.0], [0.0, -179.0]])

    def test_public_functions_are_deterministic(self) -> None:
        first = haversine_distance(OTTAWA, TORONTO)
        second = haversine_distance(OTTAWA, TORONTO)
        self.assertEqual(first, second)
        self.assertEqual(midpoint(OTTAWA, TORONTO), midpoint(OTTAWA, TORONTO))
        self.assertEqual(
            destination_point(OTTAWA, 123.0, 456.0),
            destination_point(OTTAWA, 123.0, 456.0),
        )


if __name__ == "__main__":
    unittest.main()
