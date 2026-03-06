"""API 클라이언트 테스트 (XML 파싱, 정규화)."""

from src.api.client import (
    _normalize_rent_item,
    _normalize_trade_item,
    _parse_xml_items,
    generate_year_months,
)


SAMPLE_TRADE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<response>
    <header>
        <resultCode>00</resultCode>
        <resultMsg>NORMAL SERVICE</resultMsg>
    </header>
    <body>
        <items>
            <item>
                <거래금액>    185,000</거래금액>
                <건축년도>2008</건축년도>
                <년>2024</년>
                <월>1</월>
                <일>15</일>
                <법정동>역삼동</법정동>
                <아파트>래미안</아파트>
                <전용면적>84.99</전용면적>
                <지번>123</지번>
                <지역코드>11680</지역코드>
                <층>12</층>
                <해제여부> </해제여부>
                <거래유형>중개거래</거래유형>
            </item>
        </items>
    </body>
</response>"""


SAMPLE_ERROR_XML = """<?xml version="1.0" encoding="UTF-8"?>
<response>
    <header>
        <resultCode>99</resultCode>
        <resultMsg>SERVICE ERROR</resultMsg>
    </header>
</response>"""


def test_parse_xml_items():
    items = _parse_xml_items(SAMPLE_TRADE_XML)
    assert len(items) == 1
    assert items[0]["아파트"] == "래미안"
    assert items[0]["지역코드"] == "11680"


def test_parse_xml_error():
    import pytest

    with pytest.raises(ValueError, match="API 오류"):
        _parse_xml_items(SAMPLE_ERROR_XML)


def test_normalize_trade_item():
    raw = {
        "거래금액": "    185,000",
        "건축년도": "2008",
        "년": "2024",
        "월": "1",
        "일": "15",
        "법정동": "역삼동",
        "아파트": "래미안",
        "전용면적": "84.99",
        "지번": "123",
        "지역코드": "11680",
        "층": "12",
        "해제여부": " ",
        "거래유형": "중개거래",
    }
    item = _normalize_trade_item(raw)
    assert item["apt_name"] == "래미안"
    assert item["price_10k_won"] == 185000
    assert item["area_sqm"] == 84.99
    assert item["floor"] == 12
    assert item["built_year"] == 2008


def test_normalize_rent_item():
    raw = {
        "보증금액": "30,000",
        "월세금액": "0",
        "건축년도": "2015",
        "년": "2024",
        "월": "2",
        "일": "10",
        "법정동": "삼성동",
        "아파트": "힐스테이트",
        "전용면적": "59.5",
        "지역코드": "11680",
        "층": "5",
        "계약기간": "24.02~26.01",
        "갱신요구권사용": "",
    }
    item = _normalize_rent_item(raw)
    assert item["apt_name"] == "힐스테이트"
    assert item["deposit_10k_won"] == 30000
    assert item["monthly_rent_10k_won"] == 0
    assert item["area_sqm"] == 59.5


def test_generate_year_months():
    result = generate_year_months("202310", "202402")
    expected = ["202310", "202311", "202312", "202401", "202402"]
    assert result == expected


def test_generate_year_months_single():
    result = generate_year_months("202401", "202401")
    assert result == ["202401"]
