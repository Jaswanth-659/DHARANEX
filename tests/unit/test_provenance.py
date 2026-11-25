"""Unit tests for provenance models and decoupled status dimensions."""

from datetime import datetime, timezone
import pytest
from dharanex.core.provenance import (
    AcquisitionRecord,
    AuthorityStatus,
    ContentObjectRecord,
    JudicialTreatmentRecord,
    JudicialTreatmentType,
    SignatureStatus,
    SourceTier,
)


def test_three_tier_status_model():
    """Models distinctly represent integrity, source tier, and signature status without conflating them per D-11."""
    acq = AcquisitionRecord(
        id="acq-uuid-1",
        sha256="23a1ec6b48f04c9fb8a4b787e081550bdf213fb45ba4044e4bca462f490529c1",
        source_url="https://sci.gov.in/test.pdf",
        acquisition_timestamp=datetime.now(timezone.utc).isoformat(),
        collector_name="sci_collector",
        collector_version="0.1.0",
        collection_method="DIRECT_DOWNLOAD",
        source_tier=SourceTier.OFFICIAL_PRIMARY,
        license_type="OGDL_INDIA",
        signature_status=SignatureStatus.UNVERIFIED,
    )

    # Official primary does NOT imply signature is valid
    assert acq.source_tier == SourceTier.OFFICIAL_PRIMARY
    assert acq.signature_status == SignatureStatus.UNVERIFIED

    # Authority is unassessed in Phase 1 metadata
    assert AuthorityStatus.UNASSESSED.value == "UNASSESSED"


def test_judicial_treatment_relational_record():
    """Proves judicial treatment is an evidence-backed relationship between decisions per D-12."""
    treatment = JudicialTreatmentRecord(
        id="jt-uuid-1",
        source_decision_id="decision-uuid-2024",
        target_decision_id="decision-uuid-1973",
        treatment_type=JudicialTreatmentType.DISTINGUISHED,
        source_paragraphs="paragraphs 34-36",
        treatment_date="2024-01-15",
        extraction_method="MANUAL_EDITORIAL",
        verification_status="EDITORIALLY_CONFIRMED",
        notes="Distinguished on facts regarding statutory interpretation",
    )

    assert treatment.source_decision_id == "decision-uuid-2024"
    assert treatment.target_decision_id == "decision-uuid-1973"
    assert treatment.treatment_type == JudicialTreatmentType.DISTINGUISHED
    assert treatment.source_paragraphs == "paragraphs 34-36"
