from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_calibration(path: Path | None = None) -> dict[str, Any]:
    if path is None:
        repo_config = Path(__file__).resolve().parents[3] / "config" / "calibration_v0.yaml"
        bundled = Path(__file__).resolve().parent / "calibration_v0.yaml"
        path = repo_config if repo_config.is_file() else bundled
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)
