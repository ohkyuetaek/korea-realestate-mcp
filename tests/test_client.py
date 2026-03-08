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
        <resultCode>000</resultCode>
        <resultMsg>NORMAL SERVICE</resultMsg>
    </header>
    <body>
        <items>
            <item>
                <dealAmount>    185,000</dealAmount>
                <buildYear>2008</buildYear>
                <dealYear>2024</dealYear>
                <dealMonth>1</dealMonth>
                <dealDay>15</dealDay>
                <umdNm>역삼동</umdNm>
                <aptNm>래미안</aptNm>
                <excluUseAr>84.99</excluUseAr>
                <jibun>123</jibun>
                <sggCd>11680</sggCd>
                <floor>12</floor>
                <cdealDay> </cdealDay>
                <dealingGbn>중개거래</dealingGbn>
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

# 레거시 한국어 필드 XML (폴백 테스트용)
SAMPLE_LEGACY_XML = """<?xml version="1.0" encoding="UTF-8"?>
<response>
    <header>
        <resultCode>00</resultCode>
        <resultMsg>NORMAL SERVICE</resultMsg>
    </header>
    <body>
        <items>
            <item>
                <거래금액>    100,000</거래금액>
                <건축년도>2010</건축년도>
                <년>2024</년>
                <월>3</월>
                <일>20</일>
                <법정동>삼성동</법정동>
                <아파트>테스트아파트</아파트>
                <전용면적>59.9</전용면적>
                <지번>456</지번>
                <지역코드>11680</지역코드>
                <층>5</층>
                <해제여부> </해제여부>
                <거래유형>직거래</거래유형>
            </item>
        </items>
    </body>
</response>"""


def test_parse_xml_items():
    items = _parse_xml_items(SAMPLE_TRADE_XML)
    assert len(items) == 1
    assert items[0]["aptNm"] == "래미안"
    assert items[0]["sggCd"] == "11680"


def test_parse_xml_error():
    import pytest

    with pytest.raises(ValueError, match="API 오류"):
        _parse_xml_items(SAMPLE_ERROR_XML)


def test_normalize_trade_item():
    raw = {
        "dealAmount": "    185,000",
        "buildYear": "2008",
        "dealYear": "2024",
        "dealMonth": "1",
        "dealDay": "15",
        "umdNm": "역삼동",
        "aptNm": "래미안",
        "excluUseAr": "84.99",
        "jibun": "123",
        "sggCd": "11680",
        "floor": "12",
        "cdealDay": " ",
        "dealingGbn": "중개거래",
    }
    item = _normalize_trade_item(raw)
    assert item["apt_name"] == "래미안"
    assert item["price_10k_won"] == 185000
    assert item["area_sqm"] == 84.99
    assert item["floor"] == 12
    assert item["built_year"] == 2008


def test_normalize_trade_item_legacy_korean():
    """레거시 한국어 필드명도 폴백으로 지원하는지 확인."""
    raw = {
        "거래금액": "100,000",
        "건축년도": "2010",
        "년": "2024",
        "월": "3",
        "일": "20",
        "법정동": "삼성동",
        "아파트": "테스트아파트",
        "전용면적": "59.9",
        "지번": "456",
        "지역코드": "11680",
        "층": "5",
        "해제여부": " ",
        "거래유형": "직거래",
    }
    item = _normalize_trade_item(raw)
    assert item["apt_name"] == "테스트아파트"
    assert item["price_10k_won"] == 100000


def test_normalize_rent_item():
    raw = {
        "deposit": "30,000",
        "monthlyRent": "0",
        "buildYear": "2015",
        "dealYear": "2024",
        "dealMonth": "2",
        "dealDay": "10",
        "umdNm": "삼성동",
        "aptNm": "힐스테이트",
        "excluUseAr": "59.5",
        "sggCd": "11680",
        "floor": "5",
        "contractTerm": "24.02~26.01",
        "useRRRight": "",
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
