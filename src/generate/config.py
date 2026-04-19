from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path  # noqa: TC003 — Path dung o runtime (dataclass fields, params)
from typing import Any

import yaml


@dataclass(frozen=True)
class ProjectPaths:
    root: Path
    dataset_config: Path
    operational_zones_config: Path
    hub_routing_config: Path
    wards_reference: Path


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {path}")
    return data


def get_project_paths(root: Path) -> ProjectPaths:
    return ProjectPaths(
        root=root,
        dataset_config=root / "config" / "dataset.default.yaml",
        operational_zones_config=root / "config" / "operational-zones.yaml",
        hub_routing_config=root / "config" / "hub-routing.yaml",
        wards_reference=root / "config" / "tphcm_operational_wards.csv",
    )
