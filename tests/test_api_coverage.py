from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "check_api_coverage.py"


def _check(tmp_path: Path, paths: dict[str, list[str]]) -> subprocess.CompletedProcess[str]:
    spec = tmp_path / "openapi.json"
    spec.write_text(json.dumps({"paths": {path: dict.fromkeys(methods, {}) for path, methods in paths.items()}}))
    return subprocess.run([sys.executable, str(SCRIPT), "--spec", str(spec)], capture_output=True, text=True)


def test_a_route_with_no_method_fails_by_name(tmp_path: Path) -> None:
    covered = {"/agents/{agent_id}/triggers/{trigger_id}": ["patch"], "/skills/{skill_id}/versions": ["get", "post"]}
    assert _check(tmp_path, covered).returncode == 0

    gaps = {"/agents/{agent_id}/made-up": ["get"], "/teams/{team_id}/made-up": ["get"]}
    result = _check(tmp_path, {**covered, **gaps})

    assert result.returncode == 1
    assert "GET /agents/{}/made-up has no method on Gumloop." in result.stderr
    assert "GET /agents/{}/made-up has no method on AsyncGumloop." in result.stderr
    assert result.stderr.count("has no method") == 2


def test_a_document_with_nothing_to_check_does_not_pass(tmp_path: Path) -> None:
    assert _check(tmp_path, {"/teams": ["get"]}).returncode == 2
