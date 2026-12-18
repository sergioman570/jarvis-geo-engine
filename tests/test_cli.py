"""Subprocess tests for the plain command-line shell."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "jarvis_geo_engine", *args],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class TestCli(unittest.TestCase):
    def test_distance_human(self) -> None:
        result = run_cli(
            "distance", "45.4215,-75.6972", "43.6532,-79.3832"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        distance = float(result.stdout)
        self.assertAlmostEqual(distance, 352_096.65, delta=500.0)

    def test_distance_json_and_flag_before_command(self) -> None:
        result = run_cli(
            "--json",
            "distance",
            "45.4215,-75.6972",
            "43.6532,-79.3832",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        distance = json.loads(result.stdout)
        self.assertIsInstance(distance, float)
        self.assertAlmostEqual(distance, 352_096.65, delta=500.0)

    def test_bearing_quadrants(self) -> None:
        cases = (
            ("0,0", "1,0", 0.0),
            ("0,0", "0,1", 90.0),
            ("0,0", "-1,0", 180.0),
            ("0,0", "0,-1", 270.0),
        )
        for start, end, expected in cases:
            with self.subTest(end=end):
                result = run_cli("bearing", start, end)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertAlmostEqual(float(result.stdout), expected, places=9)

    def test_midpoint_human_and_json(self) -> None:
        human = run_cli("midpoint", "0,0", "0,10")
        self.assertEqual(human.returncode, 0, human.stderr)
        latitude, longitude = (float(part) for part in human.stdout.split())
        self.assertAlmostEqual(latitude, 0.0, places=9)
        self.assertAlmostEqual(longitude, 5.0, places=9)

        machine = run_cli("midpoint", "0,0", "0,10", "--json")
        self.assertEqual(machine.returncode, 0, machine.stderr)
        self.assertEqual(json.loads(machine.stdout), [0.0, 5.0])

    def test_destination_json(self) -> None:
        result = run_cli(
            "destination",
            "0,0",
            "90",
            "111195.07973436874",
            "--json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        latitude, longitude = json.loads(result.stdout)
        self.assertAlmostEqual(latitude, 0.0, places=9)
        self.assertAlmostEqual(longitude, 1.0, places=9)

    def test_bbox_crossing_antimeridian_json(self) -> None:
        result = run_cli("bbox", "0,179", "300000", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["crosses_antimeridian"])
        self.assertGreater(payload["west"], payload["east"])
        self.assertLess(payload["longitude_span"], 10.0)
        self.assertIn("south", payload)
        self.assertIn("north", payload)

    def test_bbox_points_json(self) -> None:
        result = run_cli("--json", "bbox-points", "0,179", "0,-179")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["west"], 179.0)
        self.assertEqual(payload["east"], -179.0)
        self.assertTrue(payload["crosses_antimeridian"])
        self.assertEqual(payload["longitude_span"], 2.0)

    def test_bbox_contains(self) -> None:
        inside = run_cli(
            "bbox-contains", "-10,170,10,-170", "0,175", "--json"
        )
        self.assertEqual(inside.returncode, 0, inside.stderr)
        self.assertEqual(inside.stdout, "true\n")

        outside = run_cli("bbox-contains", "-10,170,10,-170", "0,169")
        self.assertEqual(outside.returncode, 0, outside.stderr)
        self.assertEqual(outside.stdout, "false\n")

    def test_within(self) -> None:
        inside = run_cli(
            "within",
            "45.42472222,-75.69944444",
            "45.42472222,-75.69944444",
            "0",
        )
        self.assertEqual(inside.returncode, 0, inside.stderr)
        self.assertEqual(inside.stdout, "true\n")

        outside = run_cli(
            "within", "43.6532,-79.3832", "45.4215,-75.6972", "352000"
        )
        self.assertEqual(outside.returncode, 0, outside.stderr)
        self.assertEqual(outside.stdout, "false\n")

    def test_to_dms_human(self) -> None:
        result = run_cli(
            "to-dms",
            "45.42472222",
            "-75.69944444",
            "--precision",
            "2",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout, "45°25′29.00″N, 75°41′58.00″W\n"
        )

    def test_to_dms_json(self) -> None:
        result = run_cli(
            "--json",
            "to-dms",
            "45.42472222",
            "-75.69944444",
            "--precision",
            "2",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["latitude"]["hemisphere"], "N")
        self.assertEqual(payload["latitude"]["degrees"], 45)
        self.assertEqual(payload["latitude"]["minutes"], 25)
        self.assertAlmostEqual(payload["latitude"]["seconds"], 29.0)
        self.assertEqual(payload["longitude"]["hemisphere"], "W")
        self.assertEqual(
            payload["formatted"], "45°25′29.00″N, 75°41′58.00″W"
        )
        self.assertEqual(
            payload["latitude"]["formatted"], "45°25′29.00″N"
        )

    def test_from_dms_json_round_trip(self) -> None:
        result = run_cli(
            "from-dms", "45", "25", "29", "N", "75", "41", "58", "W", "--json"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        latitude, longitude = json.loads(result.stdout)
        self.assertAlmostEqual(latitude, 45.42472222222222, places=12)
        self.assertAlmostEqual(longitude, -75.69944444444444, places=12)

    def test_places_json_and_human(self) -> None:
        machine = run_cli("places", "--json")
        self.assertEqual(machine.returncode, 0, machine.stderr)
        payload = json.loads(machine.stdout)
        self.assertEqual(len(payload), 12)
        self.assertEqual(payload[0]["name"], "Parliament Hill")
        self.assertIn("latitude", payload[0])
        self.assertIn("source", payload[0])

        human = run_cli("places")
        self.assertEqual(human.returncode, 0, human.stderr)
        lines = human.stdout.splitlines()
        self.assertEqual(len(lines), 12)
        self.assertTrue(lines[0].startswith("Parliament Hill\t"))

    def test_near_json_and_human(self) -> None:
        machine = run_cli(
            "near", "45.42472222,-75.69944444", "1000", "--json"
        )
        self.assertEqual(machine.returncode, 0, machine.stderr)
        payload = json.loads(machine.stdout)
        self.assertEqual(len(payload), 6)
        self.assertEqual(payload[0]["name"], "Parliament Hill")
        self.assertEqual(payload[0]["distance_m"], 0.0)
        distances = [item["distance_m"] for item in payload]
        self.assertEqual(distances, sorted(distances))

        human = run_cli("near", "45.42472222,-75.69944444", "1000")
        self.assertEqual(human.returncode, 0, human.stderr)
        lines = human.stdout.splitlines()
        self.assertEqual(len(lines), 6)
        self.assertIn("Parliament Hill", lines[0])

        empty = run_cli("near", "0,0", "0", "--json")
        self.assertEqual(empty.returncode, 0, empty.stderr)
        self.assertEqual(json.loads(empty.stdout), [])

    def test_clean_domain_errors(self) -> None:
        cases = (
            ("distance", "91,0", "0,0"),
            ("distance", "45,0", "not-a-coordinate"),
            ("bearing", "0,0", "0,0"),
            ("bbox", "0,0", "-1"),
            ("bbox", "0,0", "nan"),
            ("bbox-points", "0,0", "91,0"),
            ("bbox-contains", "10,0,5,1", "0,0"),
            ("within", "0,0", "0,0", "-1"),
            ("to-dms", "91", "0"),
            ("to-dms", "45", "0", "--precision", "13"),
            ("from-dms", "45", "60", "0", "N", "75", "0", "0", "W"),
            ("from-dms", "45", "0", "0", "E", "75", "0", "0", "W"),
            ("from-dms", "45", "0", "0", "N", "75", "0", "0", "N"),
            ("destination", "0,0", "0", "-10"),
            ("destination", "0,0", "nan", "10"),
        )
        for arguments in cases:
            with self.subTest(arguments=arguments):
                result = run_cli(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("error:", result.stderr)

    def test_help_lists_commands(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        for command in (
            "distance",
            "bearing",
            "midpoint",
            "destination",
            "bbox",
            "bbox-points",
            "bbox-contains",
            "within",
            "to-dms",
            "from-dms",
            "places",
            "near",
        ):
            with self.subTest(command=command):
                self.assertIn(command, result.stdout)


if __name__ == "__main__":
    unittest.main()
