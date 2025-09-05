# scripts/check_step_h.py

from __future__ import annotations      # future typing
import subprocess as sp                 # run other scripts
import sys                              # access python executable
import json                             # pretty-print

def _run(pyfile: str) -> None:
    """Run a Python script via the current interpreter and surface its output."""
    # Build the command [python, scripts\file.py]
    cmd = [sys.executable, pyfile]      # invoke with this venv's Python
    # Start the process and stream output
    print(f"\n--- Running: {pyfile} ---")     # header
    res = sp.run(cmd, capture_output=True, text=True)  # run and capture I/O
    # Echo stdout/stderr to the console for visibility
    if res.stdout:
        print(res.stdout.strip())       # print script stdout
    if res.stderr:
        print(res.stderr.strip())       # print script stderr
    # Raise on failure for easier debugging
    res.check_returncode()              # throw if non-zero exit

def main() -> None:
    """Run leakage, dedupe, and write dataset_card.md."""
    _run("scripts\\qa_leakage.py")      # run leakage QA
    _run("scripts\\qa_dedupe.py")       # run dedup QA
    _run("scripts\\dataset_card.py")    # generate dataset card

if __name__ == "__main__":              # entry
    main()                              # execute
