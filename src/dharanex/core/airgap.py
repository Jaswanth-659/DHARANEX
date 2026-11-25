"""DHARANEX Air-Gap Quarantine & Import Boundary Verification.

Enforces architectural isolation between controlled acquisition modules
(dharanex.collectors) and 100% offline downstream processing modules
(core, vault, storage, parsers, intelligence) per D-08, D-09, and AIR-01.

Note: AST import scanning and socket/DNS monkeypatching are testing and
engineering safeguards, NOT an OS-level kernel sandbox boundary.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import List, Set


class AirGapViolationError(RuntimeError):
    """Raised when an offline module attempts an outbound network connection, DNS lookup, or prohibited import."""


PROHIBITED_NETWORK_MODULES: Set[str] = {
    "httpx",
    "requests",
    "urllib",
    "urllib3",
    "aiohttp",
    "socket",
}


def verify_import_boundaries(
    package_root: Path,
    allowed_subpackages: Set[str] | None = None,
    prohibited_modules: Set[str] | None = None,
) -> List[str]:
    """Scan Python AST across non-collector modules to verify zero network library imports.

    Returns a list of violation descriptions. Empty list means 100% compliant.
    """
    root = Path(package_root).resolve()
    allowed = allowed_subpackages if allowed_subpackages is not None else {"collectors"}
    prohibited = (
        prohibited_modules
        if prohibited_modules is not None
        else {"httpx", "requests", "urllib", "urllib3", "aiohttp"}
    )

    violations: List[str] = []

    for py_file in root.rglob("*.py"):
        rel_parts = py_file.relative_to(root).parts
        # Skip files inside allowed subpackages (e.g. dharanex/collectors/)
        if any(part in allowed for part in rel_parts):
            continue

        try:
            source = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(py_file))
        except Exception as e:
            violations.append(f"{py_file}: AST parse failed ({e})")
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top_pkg = alias.name.split(".")[0]
                    if top_pkg in prohibited:
                        violations.append(
                            f"{py_file.relative_to(root)}:{node.lineno} imports prohibited network module '{alias.name}'"
                        )
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    top_pkg = node.module.split(".")[0]
                    if top_pkg in prohibited:
                        violations.append(
                            f"{py_file.relative_to(root)}:{node.lineno} imports from prohibited network module '{node.module}'"
                        )

    return violations
