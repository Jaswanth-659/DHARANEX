"""Unit tests for canonical document schemas (SCHEMA-01) and paragraph/clause segmenter (SCHEMA-02)."""

import pytest

from dharanex.core.provenance import SourceTier
from dharanex.parsers.segmenter import segment_judgment_paragraphs, segment_statute_sections
from dharanex.schemas.documents import (
    CanonicalJudgmentRecord,
    CanonicalStatuteRecord,
    ExtractionMethod,
    ExtractedJudgment,
    ExtractedStatute,
    ParagraphSegment,
    RawSourceRef,
    RelationshipVerificationStatus,
    VerifiedRelationshipRef,
)


def test_three_layer_schema_separation():
    """Strictly separates RawSourceRef, ExtractedJudgment, and VerifiedRelationshipRef per SCHEMA-01."""
    raw = RawSourceRef(
        sha256="23a1ec6b48f04c9fb8a4b787e081550bdf213fb45ba4044e4bca462f490529c1",
        acquisition_id="acq-1",
        canonical_urn="dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1",
        source_tier=SourceTier.OFFICIAL_PRIMARY,
    )
    extracted = ExtractedJudgment(
        case_title="State of Maharashtra v. ABC",
        court="Supreme Court of India",
        decision_date="2024-01-15",
        coram=["Justice A", "Justice B"],
        counsel=["Sr. Adv. X for Appellant"],
        case_numbers=["Civil Appeal No. 1234 of 2020"],
        extraction_method=ExtractionMethod.DIGITAL_PDF,
        paragraphs=[
            ParagraphSegment(
                paragraph_number=1,
                fragment_id="p1",
                text="1. Leave granted.",
            )
        ],
    )
    rel = VerifiedRelationshipRef(
        source_urn=raw.canonical_urn,
        target_urn="dhnx:in:act:central:1996:26:s34",
        relation_type="INTERPRETS",
        verification_status=RelationshipVerificationStatus.UNVERIFIED,
    )
    doc = CanonicalJudgmentRecord(raw=raw, extracted=extracted, relationships=[rel])
    assert doc.raw.sha256 == raw.sha256
    assert doc.extracted.extraction_method == ExtractionMethod.DIGITAL_PDF
    assert doc.relationships[0].verification_status == RelationshipVerificationStatus.UNVERIFIED


def test_paragraph_segmentation_preserves_numbers_headings_and_quotes():
    """Segments numbered paragraphs, headings, and verbatim quotations with #pN fragments per SCHEMA-02."""
    sample_text = """
I. BACKGROUND

1. This appeal arises out of a judgment dated 10.05.2022 passed by the High Court.

2. Section 34 of the Arbitration and Conciliation Act, 1996 reads as under:
    "34. Application for setting aside arbitral award.—(1) Recourse to a Court against an arbitral award may be made only by an application for setting aside such award..."

[3] In Associate Builders v. DDA, this Court held that patent illegality is a ground for setting aside.
"""
    segments = segment_judgment_paragraphs(
        sample_text,
        container_urn="dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1",
    )
    assert len(segments) == 3
    assert segments[0].paragraph_number == 1
    assert segments[0].fragment_id == "p1"
    assert segments[0].heading == "I. BACKGROUND"
    assert segments[0].full_urn == "dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1#p1"

    assert segments[1].paragraph_number == 2
    assert segments[1].fragment_id == "p2"
    assert len(segments[1].quoted_blocks) == 1
    assert "Application for setting aside arbitral award" in segments[1].quoted_blocks[0]

    assert segments[2].paragraph_number == 3
    assert segments[2].fragment_id == "p3"


def test_statute_section_segmentation():
    """Segments statutory sections and sub-sections with #sN and #cl_id fragments per SCHEMA-02."""
    sample_statute_text = """
Section 34. Application for setting aside arbitral award.
(1) Recourse to a Court against an arbitral award may be made only by an application.
(2) An arbitral award may be set aside by the Court only if the party furnishes proof.
[Subs. by Act 3 of 2016, s. 18]

Section 35. Finality of arbitral awards.
Subject to this Part an arbitral award shall be final and binding on the parties.
"""
    sections = segment_statute_sections(
        sample_statute_text,
        act_urn="dhnx:in:act:central:1996:26",
    )
    assert len(sections) == 2
    assert sections[0].section_number == "34"
    assert sections[0].fragment_id == "s34"
    assert sections[0].full_urn == "dhnx:in:act:central:1996:26:s34"
    assert len(sections[0].sub_sections) == 2
    assert sections[0].sub_sections[0].label == "(1)"
    assert sections[0].sub_sections[0].fragment_id == "cl_1"
    assert len(sections[0].amendment_footnotes) == 1
    assert "Act 3 of 2016" in sections[0].amendment_footnotes[0].raw_text

    assert sections[1].section_number == "35"
    assert sections[1].fragment_id == "s35"
