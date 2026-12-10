"""Vienkārša palaišana VS Code pogai: Run Python File."""
import runpy
from pathlib import Path


source = Path(__file__).resolve().parent / "zimes.py"
runpy.run_path(str(source), run_name="__main__")
