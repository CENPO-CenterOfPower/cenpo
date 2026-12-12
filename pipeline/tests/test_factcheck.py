"""Claim checker (functions/factcheck.js): fixed cases and the AZ-Fakt based evaluation. Needs Node; skipped without it."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")


def run(script):
    return subprocess.run([NODE, str(ROOT / "pipeline" / "tests" / script)], cwd=ROOT, capture_output=True, text=True, timeout=120)


def test_fixed_cases():
    r = run("factcheck_cases.mjs")
    assert r.returncode == 0, r.stderr or r.stdout


def test_azfakt_claims_are_parsed_correctly():
    r = run("factcheck_eval.mjs")
    assert r.returncode == 0, r.stderr
    summary = json.loads(r.stdout.splitlines()[0])
    assert summary["claims"] >= 1000
    assert summary["failures"] == 0, r.stdout
    assert summary["true_claims_zero_difference"] == summary["true_claims"]
