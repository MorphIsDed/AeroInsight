from pathlib import Path
import subprocess, sys

# Resolve paths from this file so the pipeline works regardless of the caller's
# current directory.
ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
# These files belonged to older pipeline versions and are no longer generated.
OBSOLETE_OUTPUTS = (
    "airport_monthly_summary.csv",
    "sql_query_validation.csv",
    "traffic_summary.csv",
)


def run(relative_script):
    """Run one pipeline stage and stop immediately if it fails."""
    subprocess.run([sys.executable, str(ROOT / relative_script)], cwd=ROOT, check=True)


def remove_obsolete_outputs(output_dir=OUTPUTS):
    """Remove only known stale reports, refusing to delete a same-named folder."""
    for filename in OBSOLETE_OUTPUTS:
        path = output_dir / filename
        if path.exists():
            if not path.is_file():
                raise IsADirectoryError(path)
            path.unlink()


def main():
    # Keep stages ordered: later steps consume files produced by earlier ones.
    run("scripts/extract_aai.py")
    run("scripts/validate_source.py")
    run("scripts/build_database.py")
    run("scripts/run_analysis.py")
    # Do not clean old reports unless the complete pipeline succeeded.
    remove_obsolete_outputs()
    print("AeroInsight pipeline completed successfully.")


if __name__ == "__main__":
    main()
