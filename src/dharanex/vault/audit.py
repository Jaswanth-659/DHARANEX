"""DHARANEX Stream-Based Vault Integrity Audit Engine.

Streams through local content-addressed vault directories to verify byte-level
cryptographic integrity against SHA-256 digests and cross-checks sidecars against
canonical SQLite database records per D-07 and VAULT-03.
Detects bitrot, tampering, missing sidecars, orphaned metadata, and discrepancies
without silently overwriting any records.
"""

from __future__ import annotations

from enum import Enum
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field
from dharanex.vault.manager import compute_sha256
from dharanex.vault.sidecar import load_sidecar


class AuditIssueType(str, Enum):
    """Categorization of audit findings in the vault."""

    HASH_MISMATCH = "HASH_MISMATCH"
    MISSING_SIDECAR = "MISSING_SIDECAR"
    ORPHANED_SIDECAR = "ORPHANED_SIDECAR"
    INVALID_JSON = "INVALID_JSON"
    METADATA_DISCREPANCY = "METADATA_DISCREPANCY"


class AuditIssue(BaseModel):
    """Individual issue detected during vault audit."""

    model_config = ConfigDict(frozen=True)

    issue_type: AuditIssueType
    file_path: str
    description: str
    details: Optional[Dict[str, Any]] = None


class VaultAuditReport(BaseModel):
    """Aggregated report of a vault integrity audit run."""

    model_config = ConfigDict(frozen=True)

    total_files_scanned: int = 0
    total_bytes_scanned: int = 0
    total_valid_files: int = 0
    total_compromised_files: int = 0
    issues: List[AuditIssue] = Field(default_factory=list)


def run_vault_audit(
    vault_root: Path,
    db_connection: Any = None,
    canonical_records_map: Optional[Dict[str, Dict[str, Any]]] = None,
) -> VaultAuditReport:
    """Stream-based audit of all files in the vault.

    Streams files chunk-by-chunk without loading entire payloads into memory.
    Cross-checks against SQLite canonical records if provided.
    """
    root = Path(vault_root).resolve()
    if not root.exists():
        return VaultAuditReport()

    issues: List[AuditIssue] = []
    total_files = 0
    total_bytes = 0
    total_valid = 0
    total_compromised = 0

    payload_files: Dict[str, Path] = {}
    sidecar_files: Dict[str, Path] = {}

    # Discover all files in vault
    for current_root, _, filenames in os.walk(root):
        cur_dir = Path(current_root)
        for fname in filenames:
            file_path = cur_dir / fname
            if fname.endswith(".meta.json"):
                # Sidecar file
                base_name = fname[:-10]  # remove .meta.json
                sidecar_files[str(cur_dir / base_name)] = file_path
            elif not fname.startswith("tmp_"):
                # Primary content artifact
                payload_files[str(file_path)] = file_path

    # Verify each payload file
    for file_key, payload_path in payload_files.items():
        total_files += 1
        is_compromised = False

        try:
            file_size = payload_path.stat().st_size
            total_bytes += file_size
        except OSError as e:
            issues.append(
                AuditIssue(
                    issue_type=AuditIssueType.HASH_MISMATCH,
                    file_path=str(payload_path),
                    description=f"Could not stat file: {e}",
                )
            )
            total_compromised += 1
            continue

        # 1. Verify byte integrity via streaming SHA-256
        expected_sha = payload_path.stem.lower()
        try:
            with open(payload_path, "rb") as f:
                actual_sha = compute_sha256(f)
        except OSError as e:
            issues.append(
                AuditIssue(
                    issue_type=AuditIssueType.HASH_MISMATCH,
                    file_path=str(payload_path),
                    description=f"Error reading file for hashing: {e}",
                )
            )
            total_compromised += 1
            continue

        if actual_sha != expected_sha:
            issues.append(
                AuditIssue(
                    issue_type=AuditIssueType.HASH_MISMATCH,
                    file_path=str(payload_path),
                    description=f"SHA-256 mismatch: expected {expected_sha}, got {actual_sha}",
                    details={"expected": expected_sha, "actual": actual_sha},
                )
            )
            is_compromised = True

        # 2. Check for matching sidecar
        sidecar_path = payload_path.parent / f"{payload_path.name}.meta.json"
        if not sidecar_path.is_file():
            issues.append(
                AuditIssue(
                    issue_type=AuditIssueType.MISSING_SIDECAR,
                    file_path=str(payload_path),
                    description=f"Missing metadata sidecar: {sidecar_path.name}",
                )
            )
        else:
            # Validate sidecar content
            try:
                sidecar = load_sidecar(sidecar_path)
                if sidecar.sha256.lower() != actual_sha:
                    issues.append(
                        AuditIssue(
                            issue_type=AuditIssueType.METADATA_DISCREPANCY,
                            file_path=str(sidecar_path),
                            description=f"Sidecar SHA-256 ({sidecar.sha256}) does not match payload ({actual_sha})",
                        )
                    )
                    is_compromised = True

                # Cross-check with DB canonical records if provided
                if canonical_records_map and actual_sha in canonical_records_map:
                    canonical_rec = canonical_records_map[actual_sha]
                    for k, expected_val in canonical_rec.items():
                        actual_val = getattr(sidecar, k, None)
                        if actual_val != expected_val:
                            issues.append(
                                AuditIssue(
                                    issue_type=AuditIssueType.METADATA_DISCREPANCY,
                                    file_path=str(sidecar_path),
                                    description=(
                                        f"Field discrepancy for '{k}': "
                                        f"Sidecar='{actual_val}' vs Canonical DB='{expected_val}'"
                                    ),
                                    details={"field": k, "sidecar": actual_val, "canonical": expected_val},
                                )
                            )

            except Exception as e:
                issues.append(
                    AuditIssue(
                        issue_type=AuditIssueType.INVALID_JSON,
                        file_path=str(sidecar_path),
                        description=f"Corrupt or invalid sidecar JSON: {e}",
                    )
                )

        if is_compromised:
            total_compromised += 1
        else:
            total_valid += 1

    # 3. Detect orphaned sidecars
    for sidecar_base, sidecar_path in sidecar_files.items():
        if sidecar_base not in payload_files:
            issues.append(
                AuditIssue(
                    issue_type=AuditIssueType.ORPHANED_SIDECAR,
                    file_path=str(sidecar_path),
                    description=f"Orphaned metadata sidecar without payload file: {sidecar_path.name}",
                )
            )

    return VaultAuditReport(
        total_files_scanned=total_files,
        total_bytes_scanned=total_bytes,
        total_valid_files=total_valid,
        total_compromised_files=total_compromised,
        issues=issues,
    )
