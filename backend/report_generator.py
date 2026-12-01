import os
import sys
import subprocess
from datetime import datetime

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

REPORT_DIR = os.path.join(PROJECT_ROOT, "reports")

os.makedirs(REPORT_DIR, exist_ok=True)


def generate_report():

    print("\nGenerating Linux Monitor Report...")

    result = subprocess.run(
        [sys.executable, os.path.join(PROJECT_ROOT, "backend", "main.py")],
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT
    )

    if result.returncode != 0:
        print("Report generation failed!")
        print(result.stderr)
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    report_file = os.path.join(
        REPORT_DIR,
        f"report_{timestamp}.txt"
    )

    with open(report_file, "w") as file:
        file.write("========== LINUX MONITOR REPORT ==========\n")
        file.write(f"Generated: {datetime.now()}\n\n")
        file.write(result.stdout)
        file.write("\n========== END OF REPORT ==========\n")

    print("\nReport generated successfully!")
    print("Location:", report_file)


if __name__ == "__main__":
    generate_report()
