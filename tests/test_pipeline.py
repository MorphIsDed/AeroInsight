import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd

import run_pipeline
from scripts import build_database, validate_source


def valid_curated_data():
    """Return one valid record shared by the database builder tests."""
    return pd.DataFrame([{
        "month": "August",
        "airport_name": "Test Airport",
        "airport_category": "Domestic Airports",
        "traffic_type": "domestic",
        "passengers_2026": 10,
        "passengers_2025": 9,
        "passengers_yoy_change_pct": 11.1,
        "movements_2026": 2,
        "movements_2025": 1,
        "movements_yoy_change_pct": 100.0,
    }])


class DatabaseBuildTests(unittest.TestCase):
    """Check input validation, successful builds, and safe replacement behavior."""

    def test_build_replaces_database_only_after_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "airport_traffic_curated.csv"
            db_path = root / "aeroinsight.db"
            db_path.write_bytes(b"previous database")
            valid_curated_data().to_csv(csv_path, index=False)

            with patch.object(build_database, "CSV", csv_path), patch.object(build_database, "DB", db_path):
                with patch.object(build_database.sqlite3, "connect", side_effect=sqlite3.OperationalError("simulated failure")):
                    with self.assertRaisesRegex(sqlite3.OperationalError, "simulated failure"):
                        build_database.main()

            self.assertEqual(db_path.read_bytes(), b"previous database")
            self.assertEqual(list(root.glob(".aeroinsight.*.tmp")), [])

    def test_rejects_missing_required_values_without_replacing_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "airport_traffic_curated.csv"
            db_path = root / "aeroinsight.db"
            db_path.write_bytes(b"previous database")
            data = valid_curated_data()
            data.loc[0, "month"] = None
            data.to_csv(csv_path, index=False)

            with patch.object(build_database, "CSV", csv_path), patch.object(build_database, "DB", db_path):
                with self.assertRaisesRegex(ValueError, "Missing values"):
                    build_database.main()

            self.assertEqual(db_path.read_bytes(), b"previous database")

    def test_successful_build_passes_integrity_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "airport_traffic_curated.csv"
            db_path = root / "aeroinsight.db"
            valid_curated_data().to_csv(csv_path, index=False)

            with patch.object(build_database, "CSV", csv_path), patch.object(build_database, "DB", db_path):
                build_database.main()

            with closing(sqlite3.connect(db_path)) as connection:
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM monthly_traffic").fetchone()[0], 1)


class PipelineCleanupTests(unittest.TestCase):
    """Ensure cleanup is limited to stale files and follows successful stages."""

    def test_cleanup_removes_only_known_obsolete_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory)
            for name in run_pipeline.OBSOLETE_OUTPUTS:
                (output_dir / name).write_text("stale", encoding="utf-8")
            current = output_dir / "monthly_totals.csv"
            current.write_text("current", encoding="utf-8")
            docs = output_dir / "RESULTS_SUMMARY.md"
            docs.write_text("preserved", encoding="utf-8")

            run_pipeline.remove_obsolete_outputs(output_dir)

            self.assertFalse(any((output_dir / name).exists() for name in run_pipeline.OBSOLETE_OUTPUTS))
            self.assertTrue(current.exists())
            self.assertTrue(docs.exists())

    def test_cleanup_runs_only_after_every_pipeline_stage_succeeds(self):
        with patch.object(run_pipeline, "run") as run_stage, patch.object(run_pipeline, "remove_obsolete_outputs") as cleanup:
            run_pipeline.main()

        self.assertEqual(run_stage.call_count, 4)
        cleanup.assert_called_once_with()
        self.assertEqual(
            [call.args[0] for call in run_stage.call_args_list],
            [
                "scripts/extract_aai.py",
                "scripts/validate_source.py",
                "scripts/build_database.py",
                "scripts/run_analysis.py",
            ],
        )

    def test_failed_stage_does_not_clean_old_outputs(self):
        with patch.object(run_pipeline, "run", side_effect=[None, RuntimeError("failed")]), patch.object(run_pipeline, "remove_obsolete_outputs") as cleanup:
            with self.assertRaisesRegex(RuntimeError, "failed"):
                run_pipeline.main()

        cleanup.assert_not_called()


class SourceValidationTests(unittest.TestCase):
    """Cover source PDF validation errors that are easy to miss in full runs."""

    def test_grand_total_rejects_pdf_without_requested_page(self):
        fake_pdf = MagicMock()
        fake_pdf.pages = [MagicMock()]
        with patch("scripts.validate_source.pdfplumber.open") as open_pdf:
            open_pdf.return_value.__enter__.return_value = fake_pdf
            with self.assertRaisesRegex(ValueError, "page 4"):
                validate_source.grand_total(Path("source.pdf"), 3)


if __name__ == "__main__":
    unittest.main()
