from pathlib import Path
import subprocess, sys

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
OBSOLETE_OUTPUTS = (
    "airport_monthly_summary.csv",
    "sql_query_validation.csv",
    "traffic_summary.csv",
)


def run(relative_script):
    subprocess.run([sys.executable, str(ROOT / relative_script)], cwd=ROOT, check=True)


def remove_obsolete_outputs(output_dir=OUTPUTS):
    for filename in OBSOLETE_OUTPUTS:
        path = output_dir / filename
        if path.exists():
            if not path.is_file():
                raise IsADirectoryError(path)
            path.unlink()


def main():
    run("scripts/extract_aai.py")
    run("scripts/validate_source.py")
    run("scripts/build_database.py")
    run("scripts/run_analysis.py")
    remove_obsolete_outputs()
    print("AeroInsight pipeline completed successfully.")


if __name__ == "__main__":
    main()
