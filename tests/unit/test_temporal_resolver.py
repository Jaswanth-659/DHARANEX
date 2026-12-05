"""Unit tests for Point-in-Time Statutory Resolution Engine (TEMP-04)."""

from datetime import date
from pathlib import Path
import pytest

from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.temporal.models import AmendmentOperation, AmendmentOperationType
from dharanex.temporal.resolver import TemporalResolutionStatus, TemporalResolver
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_point_in_time_multi_amendment_resolution(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Reconstructs exact statutory text across pre-enactment, original, amended, and repealed dates."""
    conn = get_database_connection(tmp_path / "resolver.db")
    initialize_schema(conn)

    try:
        resolver = TemporalResolver(conn)
        sec_urn = "dhnx:in:act:central:1996:26:s34"
        act_urn = "dhnx:in:act:central:1996:26"

        # Register original enactment (1996-08-22)
        resolver.register_initial_version(
            section_urn=sec_urn,
            act_urn=act_urn,
            effective_date=date(1996, 8, 22),
            text="Section 34 (1996): Public policy includes patent illegality.",
        )

        # Apply 2015 Amendment (effective 2015-10-23) with saving clause
        resolver.apply_amendment(
            AmendmentOperation(
                id="am-2015",
                target_section_urn=sec_urn,
                amending_act_urn="dhnx:in:act:central:2016:3",
                amending_section_ref="s. 18",
                operation_type=AmendmentOperationType.SUBSTITUTION,
                effective_date=date(2015, 10, 23),
                is_retrospective=False,
                saving_clause_text="Does not apply to arbitral proceedings commenced before 23-10-2015.",
                resulting_text="Section 34 (2015): Patent illegality narrowed for domestic awards only.",
            )
        )

        # Apply 2019 Amendment (effective 2019-08-30)
        resolver.apply_amendment(
            AmendmentOperation(
                id="am-2019",
                target_section_urn=sec_urn,
                amending_act_urn="dhnx:in:act:central:2019:33",
                amending_section_ref="s. 7",
                operation_type=AmendmentOperationType.SUBSTITUTION,
                effective_date=date(2019, 8, 30),
                resulting_text="Section 34 (2019): Proof established on the basis of record of arbitral tribunal.",
            )
        )

        # 1. Pre-enactment date (1995-01-01)
        res_1995 = resolver.resolve_at_date(sec_urn, date(1995, 1, 1))
        assert res_1995.status == TemporalResolutionStatus.NOT_IN_FORCE
        assert res_1995.text is None

        # 2. Original enactment date (2005-06-15)
        res_2005 = resolver.resolve_at_date(sec_urn, date(2005, 6, 15))
        assert res_2005.status == TemporalResolutionStatus.IN_FORCE
        assert "1996" in res_2005.text
        assert res_2005.version_number == 1

        # 3. Post-2015 / Pre-2019 date (2017-05-01)
        res_2017 = resolver.resolve_at_date(sec_urn, date(2017, 5, 1))
        assert res_2017.status == TemporalResolutionStatus.IN_FORCE
        assert "2015" in res_2017.text
        assert res_2017.version_number == 2
        assert any("23-10-2015" in sc for sc in res_2017.applicable_saving_clauses)

        # 4. Post-2019 date (2024-01-15)
        res_2024 = resolver.resolve_at_date(sec_urn, date(2024, 1, 15))
        assert res_2024.status == TemporalResolutionStatus.IN_FORCE
        assert "2019" in res_2024.text
        assert res_2024.version_number == 3

        # 5. Apply Repeal (effective 2025-01-01)
        resolver.apply_amendment(
            AmendmentOperation(
                id="am-2025-repeal",
                target_section_urn=sec_urn,
                amending_act_urn="dhnx:in:act:central:2025:1",
                operation_type=AmendmentOperationType.REPEAL,
                effective_date=date(2025, 1, 1),
                saving_clause_text="Pending proceedings saved.",
            )
        )
        res_2025 = resolver.resolve_at_date(sec_urn, date(2025, 6, 1))
        assert res_2025.status == TemporalResolutionStatus.REPEALED
        assert res_2025.text is None
        assert "Pending proceedings saved." in res_2025.applicable_saving_clauses
    finally:
        conn.close()
