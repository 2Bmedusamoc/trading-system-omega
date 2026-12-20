"""Project directory resolution (cross-platform, pathlib only).

Root = $OMEGA_HOME if set, else the nearest parent of the current directory
containing ``pyproject.toml``, else the current directory.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def project_root() -> Path:
    env = os.environ.get("OMEGA_HOME")
    if env:
        return Path(env).expanduser().resolve()
    cwd = Path.cwd().resolve()
    for p in (cwd, *cwd.parents):
        if (p / "pyproject.toml").exists() and (p / "src" / "trading_system").exists():
            return p
    return cwd


@dataclass(frozen=True)
class ProjectPaths:
    root: Path

    @classmethod
    def default(cls) -> ProjectPaths:
        return cls(project_root())

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def experiments(self) -> Path:
        return self.root / "experiments" / "results"

    @property
    def configurations(self) -> Path:
        return self.root / "experiments" / "configurations"

    @property
    def reports(self) -> Path:
        return self.root / "reports"
