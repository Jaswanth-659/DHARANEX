"""Unit tests verifying SQLite repositories conform to STORE-02 Protocol interfaces."""

from pathlib import Path
import pytest

from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.interfaces import (
    AcquisitionStore,
    AmendmentOperationStore,
    CitationAliasStore,
    ContentObjectStore,
    CoverageGapStore,
    JudicialTreatmentStore,
    LegalSourceStore,
    LegislativeEventStore,
    QuarantineStore,
    StatutoryVersionStore,
)
from dharanex.storage.repositories import (
    AcquisitionRepository,
    AmendmentOperationRepository,
    CitationAliasRepository,
    ContentObjectRepository,
    CoverageGapRepository,
    JudicialTreatmentRepository,
    LegalSourceRepository,
    LegislativeEventRepository,
    QuarantineRepository,
    StatutoryVersionRepository,
)


def test_sqlite_repositories_satisfy_store_protocols(tmp_path: Path):
    """All SQLite repositories implement their runtime-checkable STORE-02 Protocols."""
    conn = get_database_connection(tmp_path / "iface.db")
    initialize_schema(conn)
    try:
        assert isinstance(ContentObjectRepository(conn), ContentObjectStore)
        assert isinstance(AcquisitionRepository(conn), AcquisitionStore)
        assert isinstance(CitationAliasRepository(conn), CitationAliasStore)
        assert isinstance(JudicialTreatmentRepository(conn), JudicialTreatmentStore)
        assert isinstance(QuarantineRepository(conn), QuarantineStore)
        assert isinstance(LegalSourceRepository(conn), LegalSourceStore)
        assert isinstance(CoverageGapRepository(conn), CoverageGapStore)
        assert isinstance(LegislativeEventRepository(conn), LegislativeEventStore)
        assert isinstance(StatutoryVersionRepository(conn), StatutoryVersionStore)
        assert isinstance(AmendmentOperationRepository(conn), AmendmentOperationStore)
    finally:
        conn.close()
