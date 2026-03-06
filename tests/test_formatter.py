"""응답 포맷터 테스트."""

from src.utils.formatter import _format_price, format_trade_markdown


def test_format_price_billion():
    assert _format_price(150000) == "15억"


def test_format_price_billion_and_remainder():
    assert _format_price(125000) == "12억 5,000만"


def test_format_price_under_billion():
    assert _format_price(8500) == "8,500만"


def test_format_price_zero():
    assert _format_price(0) == "0"


def test_format_trade_markdown():
    trades = [
        {
            "apt_name": "테스트아파트",
            "area_sqm": 84.9,
            "floor": 12,
            "price_10k_won": 150000,
            "month": 1,
            "day": 15,
            "built_year": 2010,
        }
    ]
    result = format_trade_markdown("강남구", "202401", trades, 1)
    assert "강남구" in result
    assert "테스트아파트" in result
    assert "84.9" in result
    assert "15억" in result


def test_format_trade_markdown_truncation():
    trades = [
        {
            "apt_name": f"아파트{i}",
            "area_sqm": 60.0,
            "floor": i,
            "price_10k_won": 50000 + i * 1000,
            "month": 1,
            "day": i,
            "built_year": 2020,
        }
        for i in range(30)
    ]
    result = format_trade_markdown("송파구", "202401", trades, 30, max_display=5)
    assert "상위 5건" in result
