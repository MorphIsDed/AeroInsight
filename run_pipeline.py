from pathlib import Path
import subprocess, sys

ROOT = Path(__file__).resolve().parent
def run(relative_script):
    subprocess.run([sys.executable, str(ROOT / relative_script)], cwd=ROOT, check=True)

if __name__ == "__main__":
    run("scripts/extract_aai.py")
    run("scripts/validate_source.py")
    run("scripts/build_database.py")
    run("scripts/run_analysis.py")
    print("AeroInsight pipeline completed successfully.")
