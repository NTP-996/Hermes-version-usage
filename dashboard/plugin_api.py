"""Dashboard plugin API: the routes behind the panel "Tokens by Hermes version" and the Version lab.

Mounted by Hermes at ``/api/plugins/version-usage/``. A route checks its input, calls one service of
the ``version_usage`` package next to it, and turns the result or the failure into an answer. Hermes
imports this file standalone, so the package is loaded by path below.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

from fastapi import APIRouter, HTTPException, Query

_CORE_PACKAGE = "hermes_version_usage_core"


def _core(submodule: str) -> ModuleType:
    """Import ``version_usage.<submodule>`` from this folder under a private package name."""
    if _CORE_PACKAGE not in sys.modules:
        package_dir = Path(__file__).with_name("version_usage")
        spec = importlib.util.spec_from_file_location(
            _CORE_PACKAGE,
            package_dir / "__init__.py",
            submodule_search_locations=[str(package_dir)],
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {package_dir}")
        package = importlib.util.module_from_spec(spec)
        sys.modules[_CORE_PACKAGE] = package
        spec.loader.exec_module(package)
    return importlib.import_module(f"{_CORE_PACKAGE}.{submodule}")


if TYPE_CHECKING:
    from version_usage import aggregate, lab_service, summary_service
else:
    aggregate = _core("aggregate")
    lab_service = _core("lab_service")
    summary_service = _core("summary_service")

router = APIRouter()


@router.get("/summary")
def summary(
    model: str = Query("", description="only sessions on this model; empty = all models"),
    source: str = Query("all", description="all | interactive | automated"),
) -> dict[str, object]:
    """Per-version token spending, newest version first (plain ``def``: runs off the event loop)."""
    if source not in aggregate.SOURCE_FILTERS:
        raise HTTPException(
            status_code=400, detail=f"source must be one of {sorted(aggregate.SOURCE_FILTERS)}"
        )
    return asdict(summary_service.summary(model or None, source))


@router.get("/lab")
def lab_status() -> dict[str, object]:
    """Installed lab versions, their last test run, and the per-prompt token comparison."""
    return lab_service.status()


@router.post("/lab/run")
def lab_run(version: str = Query(..., description="one of the lab versions")) -> dict[str, object]:
    """Start the test suite on one lab version in a detached runner process."""
    try:
        return {"job": lab_service.start_run(version)}
    except lab_service.NotInstalledError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except lab_service.BusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
