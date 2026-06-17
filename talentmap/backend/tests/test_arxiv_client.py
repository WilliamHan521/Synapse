import pytest
from services.arxiv_client import _parse_arxiv_xml


def test_parse_arxiv_xml_with_extra_fields():
    xml = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2401.00001</id>
        <title>Test Paper Title</title>
        <summary>This is a test abstract</summary>
        <author><name>John Doe</name></author>
        <arxiv:comment>Accepted to CVPR 2024, 8 pages</arxiv:comment>
        <category term="cs.CV"/>
        <arxiv:doi>10.1234/test</arxiv:doi>
        <published>2024-01-15T18:30:00Z</published>
      </entry>
    </feed>"""
    results = _parse_arxiv_xml(xml)
    assert len(results) == 1
    assert results[0]["arxiv_comment"] == "Accepted to CVPR 2024, 8 pages"
    assert results[0]["arxiv_categories"] == ["cs.CV"]
    assert results[0]["arxiv_doi"] == "10.1234/test"
    assert results[0]["published_date"] == "2024-01-15T18:30:00Z"


def test_parse_arxiv_xml_without_extra_fields():
    xml = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2401.00001</id>
        <title>Test Paper Title</title>
        <summary>This is a test abstract</summary>
        <author><name>John Doe</name></author>
        <published>2024-01-15T18:30:00Z</published>
      </entry>
    </feed>"""
    results = _parse_arxiv_xml(xml)
    assert len(results) == 1
    assert results[0]["arxiv_comment"] is None
    assert results[0]["arxiv_categories"] == []
    assert results[0]["arxiv_doi"] is None
