"""End-to-end integration test for Phase 4: Temporal Legislation & Amendment Engine."""

from datetime import date
from pathlib import Path
import pytest

from dharanex.core.airgap import verify_import_boundaries
from dharanex.core.identity import generate_statute_urn
from dharanex.parsers.indiacode_statute import IndiaCodeStatuteParser
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import LegislativeEventRepository
from dharanex.temporal.models import (
    AmendmentOperation,
    AmendmentOperationType,
    LegislativeEvent,
)
from dharanex.temporal.resolver import TemporalResolutionStatus, TemporalResolver
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_phase4_statute_parsing_and_temporal_reconstruction_offline(
    tmp_path: Path, enforce_air_gap  # noqa: F811
):
    """Extracts an Act via IndiaCodeStatuteParser, builds version tree, and resolves historical dates offline."""
    conn = get_database_connection(tmp_path / "phase4.db")
    initialize_schema(conn)

    act_html = (
        b"<html><body><h1>Arbitration and Conciliation Act, 1996</h1>"
        b"<p>Act No. 26 of 1996</p>"
        b"<p>Section 34. Application for setting aside arbitral award.</p>"
        b"<p>(1) Recourse to a Court against an arbitral award may be made.</p>"
        b"</body></html>"
    )

    try:
        act_urn = generate_statute_urn("central", 1996, 26)
        sec34_urn = generate_statute_urn("central", 1996, 26, section="34")

        statute = IndiaCodeStatuteParser().extract_statute(
            act_html, mime_type="text/html", act_urn=act_urn
        )
        assert len(statute.sections) == 1

        ev_repo = LegislativeEventRepository(conn)
        ev_1996 = LegislativeEvent(
            id="ev-1996-26",
            act_urn=act_urn,
            assent_date=date(1996, 8, 16),
            gazette_date=date(1996, 8, 19),
            enforcement_date=date(1996, 8, 22),
            gazette_notification_ref="G.S.R. 375(E)",
        )
        ev_repo.upsert(ev_1996)

        resolver = TemporalResolver(conn)
        resolver.register_initial_version(
            section_urn=sec34_urn,
            act_urn=act_urn,
            effective_date=ev_1996.effective_date,
            text=statute.sections[0].text,
            legislative_event_id=ev_1996.id,
        )

        # Insert new section 34(2A) via 2015 Amendment
        sec34_2a_urn = f"{sec34_urn}_2A"
        resolver.apply_amendment(
            AmendmentOperation(
                target_section_urn=sec34_2a_urn,
                amending_act_urn=generate_statute_urn("central", 2016, 3),
                amending_section_ref="s. 18(II)",
                operation_type=AmendmentOperationType.INSERTION,
                effective_date=date(2015, 10, 23),
                resulting_text="(2A) An arbitral award arising out of arbitrations other than international commercial arbitrations may also be set aside by the Court...",
            )
        )

        assert resolver.resolve_at_date(sec34_2a_urn, date(2010, 1, 1)).status == TemporalResolutionStatus.NOT_IN_FORCE
        res_2018 = resolver.resolve_at_date(sec34_2a_urn, date(2018, 1, 1))
        assert res_2018.status == TemporalResolutionStatus.IN_FORCE
        assert "patent illegality" in (res_2018.text or "").lower() or "(2A)" in (res_2018.text or "")

        package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
        assert verify_import_boundaries(package_root) == []
    finally:
        conn.close()
