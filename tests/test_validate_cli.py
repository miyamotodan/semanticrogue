"""La CLI di validazione: exit code per livello di severity (via subprocess).

Dimostra la decisione di progetto: Violation blocca sempre, Warning e Info
segnalano e bloccano solo se richiesto con --min-severity.
"""
import subprocess
import sys

from tools.common import ROOT

VIOLATION_CASE = "tests/invalid/no-main-quest.ttl"
WARNING_CASE = "tests/invalid/danger-curve-inverted.ttl"
INFO_CASE = "tests/invalid/missing-bilingual-annotations.ttl"


def run_validate(*args):
    """Lancia tools.validate con gli argomenti dati; ritorna il CompletedProcess."""
    return subprocess.run(
        [sys.executable, "-m", "tools.validate", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=ROOT, timeout=120,
    )


def test_authored_dataset_passes_at_every_level():
    for level in ("violation", "warning", "info"):
        result = run_validate("--min-severity", level)
        assert result.returncode == 0, f"livello {level}: {result.stdout}\n{result.stderr}"
    assert "Violation: 0  Warning: 0  Info: 0" in run_validate().stdout


def test_violation_blocks_at_every_level():
    for level in ("violation", "warning", "info"):
        result = run_validate("--data", VIOLATION_CASE, "--min-severity", level)
        assert result.returncode == 1, f"livello {level}: {result.stdout}"


def test_warning_does_not_block_by_default():
    assert run_validate("--data", WARNING_CASE).returncode == 0
    assert run_validate("--data", WARNING_CASE, "--min-severity", "warning").returncode == 1
    assert run_validate("--data", WARNING_CASE, "--min-severity", "info").returncode == 1


def test_info_blocks_only_at_info_level():
    assert run_validate("--data", INFO_CASE).returncode == 0
    assert run_validate("--data", INFO_CASE, "--min-severity", "warning").returncode == 0
    assert run_validate("--data", INFO_CASE, "--min-severity", "info").returncode == 1


def test_summary_counts_are_reported():
    out = run_validate("--data", WARNING_CASE).stdout
    assert "Warning: 1" in out
    assert "Violation: 0" in out


def test_missing_file_exits_2():
    result = run_validate("--data", "tests/invalid/non-esiste.ttl")
    assert result.returncode == 2
    assert "non trovato" in result.stderr.lower()


def test_unknown_severity_is_rejected():
    result = run_validate("--min-severity", "critical")
    assert result.returncode == 2  # argparse rifiuta il valore
