"""Unit tests for offline IndiaCodeStatuteParser (HTML and extracted text)."""

import pytest

from dharanex.parsers.indiacode_statute import IndiaCodeStatuteParser
from dharanex.schemas.documents import ExtractionMethod
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_indiacode_html_statute_parser(enforce_air_gap):  # noqa: F811
    """Extracts act title, number, year, statement of objects, sections, schedules, and footnotes."""
    html_bytes = b"""
    <html>
      <head><title>The Arbitration and Conciliation Act, 1996</title></head>
      <body>
        <h1 class="act-title">The Arbitration and Conciliation Act, 1996</h1>
        <div class="act-meta">Act No. 26 of 1996</div>
        <div id="statement-of-objects">
          <h2>Statement of Objects and Reasons</h2>
          <p>An Act to consolidate and amend the law relating to domestic arbitration.</p>
        </div>
        <div class="sections">
          <p>Section 34. Application for setting aside arbitral award.</p>
          <p>(1) Recourse to a Court against an arbitral award may be made only by an application.</p>
          <p>[Subs. by Act 3 of 2016, s. 18]</p>
          <p>Section 35. Finality of arbitral awards.</p>
          <p>An arbitral award shall be final and binding on the parties.</p>
        </div>
        <div class="schedules">
          <h3>THE FIRST SCHEDULE</h3>
          <p>Convention on the Recognition and Enforcement of Foreign Arbitral Awards.</p>
        </div>
      </body>
    </html>
    """

    parser = IndiaCodeStatuteParser()
    assert parser.can_parse("text/html", "act")

    statute = parser.extract_statute(
        html_bytes,
        mime_type="text/html",
        act_urn="dhnx:in:act:central:1996:26",
    )
    assert statute.extraction_method == ExtractionMethod.HTML_DSPACE
    assert "Arbitration and Conciliation Act, 1996" in (statute.act_title or "")
    assert statute.act_number == "26"
    assert statute.year == 1996
    assert "consolidate and amend" in (statute.statement_of_objects or "")
    assert len(statute.sections) == 2
    assert statute.sections[0].section_number == "34"
    assert statute.sections[0].full_urn == "dhnx:in:act:central:1996:26:s34"
    assert len(statute.sections[0].amendment_footnotes) == 1
    assert len(statute.schedules) == 1
    assert "FIRST SCHEDULE" in statute.schedules[0].schedule_number
