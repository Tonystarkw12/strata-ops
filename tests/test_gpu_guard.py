#!/usr/bin/env python3
"""Run the guard against a fake nvidia-smi CSV fixture."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "bin" / "strata-gpu-guard"


def run_case(name, rows, expected):
    with tempfile.TemporaryDirectory() as directory:
        query = Path(directory) / "nvidia-smi"
        query.write_text("#!/bin/sh\nprintf '%s' '" + rows + "'\n")
        query.chmod(0o755)
        env = dict(os.environ, STRATA_GPU_GUARD_QUERY=str(query))
        env.pop("STRATA_GPU_GUARD_MIN_PERCENT", None)
        env.pop("STRATA_GPU_GUARD_MIN_GPUS", None)
        result = subprocess.run([sys.executable, "-I", str(GUARD)], env=env, capture_output=True, text=True)
        output = result.stdout + result.stderr
        if result.returncode != expected:
            raise SystemExit(f"FAIL {name}: exit {result.returncode}, expected {expected}\n{output}")
        print(f"PASS {name}: exit {result.returncode}")


run_case("idle", "0, 4, 49140\n1, 4, 49140\n2, 1, 49140\n3, 1, 49140\n", 0)
run_case("full", "0, 46000, 49140\n1, 46000, 49140\n2, 46000, 49140\n3, 46000, 49140\n", 1)
run_case("three-busy", "0, 46000, 49140\n1, 46000, 49140\n2, 46000, 49140\n3, 4, 49140\n", 0)
run_case("no-data", "", 1)
