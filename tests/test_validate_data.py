import json
import tempfile
import unittest
from pathlib import Path

import validate_data


class ValidateDataTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        (self.root / "appdetails").mkdir()
        self.write_json("categories.json", {"2": "Single-player"})
        self.write_json("genres.json", {"1": "Action"})
        self.write_json(
            "appdetails/appID_10.json",
            {
                "steam_appid": 10,
                "categories": [{"id": 2, "description": "Single-player"}],
                "genres": [{"id": "1", "description": "Action"}],
            },
        )
        self.write_json(
            "steamspy.json",
            {"10": {"steam_appid": 10, "categories": [2], "genres": [1]}},
        )
        (self.root / "successful_appIDs.txt").write_text("10\n", encoding="utf-8")
        (self.root / "faulty_appIDs.txt").write_text("", encoding="utf-8")

    def tearDown(self):
        self.temporary_directory.cleanup()

    def write_json(self, relative_path, value):
        path = self.root / relative_path
        path.write_text(json.dumps(value), encoding="utf-8")

    def test_valid_dataset_and_manifest(self):
        report = validate_data.inspect_dataset(self.root)
        self.assertEqual(sum(report["issues"].values()), 0)
        self.assertEqual(report["counts"]["appdetails_files"], 1)
        manifest = validate_data.build_manifest(report, "2026-01-01T00:00:00Z")
        self.assertEqual(validate_data.manifest_diff(manifest, report), "")

    def test_reports_id_and_reference_inconsistencies(self):
        self.write_json(
            "appdetails/appID_10.json",
            {
                "steam_appid": 11,
                "categories": [{"id": 99, "description": "Unknown"}],
                "genres": [{"id": "1", "description": "Action"}],
            },
        )
        self.write_json(
            "steamspy.json",
            {"10": {"steam_appid": 11, "categories": [2], "genres": [99]}},
        )
        (self.root / "successful_appIDs.txt").write_text(
            "10\n10\n11\n", encoding="utf-8"
        )
        (self.root / "faulty_appIDs.txt").write_text("10\n10\n", encoding="utf-8")

        report = validate_data.inspect_dataset(self.root)

        self.assertEqual(report["issues"]["appdetails_appid_mismatch"], 1)
        self.assertEqual(report["issues"]["duplicate_successful_appids"], 1)
        self.assertEqual(report["issues"]["duplicate_faulty_appids"], 1)
        self.assertEqual(report["issues"]["successful_faulty_overlap"], 1)
        self.assertEqual(report["issues"]["successful_without_appdetails"], 1)
        self.assertEqual(report["issues"]["unknown_category_references"], 1)
        self.assertEqual(report["issues"]["unknown_genre_references"], 1)
        self.assertEqual(report["issues"]["steamspy_appid_mismatch"], 1)

    def test_reports_invalid_json_and_non_object_records(self):
        (self.root / "appdetails" / "appID_10.json").write_text(
            "[1, 2]", encoding="utf-8"
        )
        (self.root / "appdetails" / "appID_11.json").write_text(
            "{", encoding="utf-8"
        )
        (self.root / "successful_appIDs.txt").write_text(
            "10\n11\n", encoding="utf-8"
        )

        report = validate_data.inspect_dataset(self.root)

        self.assertEqual(report["issues"]["invalid_appdetails_record"], 1)
        self.assertEqual(report["issues"]["invalid_appdetails_json"], 1)

    def test_manifest_diff_detects_count_drift(self):
        baseline = validate_data.inspect_dataset(self.root)
        manifest = validate_data.build_manifest(baseline, "2026-01-01T00:00:00Z")
        self.write_json(
            "appdetails/appID_11.json",
            {"steam_appid": 11, "categories": [], "genres": []},
        )

        difference = validate_data.manifest_diff(
            manifest, validate_data.inspect_dataset(self.root)
        )

        self.assertIn("appdetails_files", difference)
        self.assertIn("appdetails_not_in_successful", difference)


if __name__ == "__main__":
    unittest.main()
