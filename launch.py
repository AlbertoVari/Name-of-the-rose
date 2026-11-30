"""Start the app on Databricks' assigned port, without shell interpolation."""
from pathlib import Path
import os
import sys

from rose_app.catalog import DATASETS, load_dataset, verify_package


def command():
    port = int(os.environ.get("DATABRICKS_APP_PORT", "8000"))
    if not 1 <= port <= 65535:
        raise ValueError("DATABRICKS_APP_PORT must be between 1 and 65535")
    return [sys.executable, "-m", "streamlit", "run", str(Path(__file__).with_name("app.py")),
            "--server.address=0.0.0.0", f"--server.port={port}", "--server.headless=true",
            "--browser.gatherUsageStats=false"]


if __name__ == "__main__":
    verify_package()
    for key in DATASETS:
        load_dataset(key)  # Fail startup if assets are missing/inconsistent.
    argv = command()
    os.execv(argv[0], argv)
