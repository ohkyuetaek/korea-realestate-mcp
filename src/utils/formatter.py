"""응답 포맷터 (Markdown / JSON)."""

from __future__ import annotations

import json
from typing import Any


def format_trade_markdown(
    region: str,
    year_month: str,
    trades: list[dict],
    total_count: int,
    max_display: int = 20,
) -> str:
    """매매 거래 목록을 Markdown 테이블로 포맷팅."""
    ym_display = f"{year_month[:4]}년 {int(year_month[4:])}월"
    lines = [
        f"## {region} 아파트 매매 실거래가 ({ym_display})",
        "",
        f"총 **{total_count}건** 거래",
        "",
        "| 아파트 | 전용면적 | 층 | 거래금액 | 거래일 | 건축년도 |",
        "|--------|----------|-----|----------|--------|----------|",
    ]
    for t in trades[:max_display]:
        price = _format_price(t.get("price_10k_won", 0))
        day = t.get("day", 0)
        month = t.get("month", 0)
        lines.append(
            f"| {t.get('apt_name', '')} | {t.get('area_sqm', 0)}㎡ "
            f"| {t.get('floor', 0)}층 | {price} | {month}/{day} "
            f"| {t.get('built_year', '')} |"
        )
    if total_count > max_display:
        lines.append("")
        lines.append(
            f"*최근 거래 기준 상위 {max_display}건 표시. "
            f"전체 데이터는 json 형식으로 요청하세요.*"
        )
    return "\n".join(lines)


def format_rent_markdown(
    region: str,
    year_month: str,
    rents: list[dict],
    total_count: int,
    max_display: int = 20,
) -> str:
    """전월세 거래 목록을 Markdown 테이블로 포맷팅."""
    ym_display = f"{year_month[:4]}년 {int(year_month[4:])}월"
    lines = [
        f"## {region} 아파트 전월세 실거래가 ({ym_display})",
        "",
        f"총 **{total_count}건** 거래",
        "",
        "| 아파트 | 전용면적 | 층 | 보증금 | 월세 | 유형 | 거래일 |",
        "|--------|----------|-----|--------|------|------|--------|",
    ]
    for r in rents[:max_display]:
        deposit = _format_price(r.get("deposit_10k_won", 0))
        monthly = _format_price(r.get("monthly_rent_10k_won", 0)) if r.get("monthly_rent_10k_won", 0) > 0 else "-"
        rent_type = "월세" if r.get("monthly_rent_10k_won", 0) > 0 else "전세"
        day = r.get("day", 0)
        month = r.get("month", 0)
        lines.append(
            f"| {r.get('apt_name', '')} | {r.get('area_sqm', 0)}㎡ "
            f"| {r.get('floor', 0)}층 | {deposit} | {monthly} | {rent_type} | {month}/{day} |"
        )
    if total_count > max_display:
        lines.append("")
        lines.append(
            f"*최근 거래 기준 상위 {max_display}건 표시. "
            f"전체 데이터는 json 형식으로 요청하세요.*"
        )
    return "\n".join(lines)


def format_trend_markdown(
    region: str,
    start_ym: str,
    end_ym: str,
    monthly_stats: list[dict],
    summary: dict,
    apt_name: str | None = None,
) -> str:
    """시세 추이 분석 결과를 Markdown으로 포맷팅."""
    title = f"{region}"
    if apt_name:
        title += f" {apt_name}"
    period = f"{start_ym[:4]}.{start_ym[4:]}~{end_ym[:4]}.{end_ym[4:]}"
    lines = [
        f"## {title} 시세 추이 ({period})",
        "",
        "| 년월 | 평균가 | 중앙값 | 최고가 | 최저가 | 거래량 | 전월비 |",
        "|------|--------|--------|--------|--------|--------|--------|",
    ]
    for s in monthly_stats:
        mom = s.get("mom_change", None)
        mom_str = f"{mom:+.1f}%" if mom is not None else "-"
        lines.append(
            f"| {s['year_month']} | {_format_price(s['avg_price'])} "
            f"| {_format_price(s['median_price'])} | {_format_price(s['max_price'])} "
            f"| {_format_price(s['min_price'])} | {s['count']}건 | {mom_str} |"
        )
    lines.append("")
    lines.append("### 요약")
    lines.append(f"- 전체 변동률: **{summary.get('total_change_pct', 0):+.1f}%**")
    if summary.get("annualized_return") is not None:
        lines.append(f"- 연환산 수익률: **{summary['annualized_return']:+.1f}%**")
    lines.append(f"- 총 거래량: **{summary.get('total_count', 0)}건**")
    return "\n".join(lines)


def format_comparison_markdown(
    year_month: str,
    comparisons: list[dict],
) -> str:
    """지역 비교 결과를 Markdown으로 포맷팅."""
    ym_display = f"{year_month[:4]}년 {int(year_month[4:])}월"
    lines = [
        f"## 지역 비교 ({ym_display})",
        "",
        "| 지역 | 평균가 | 중앙값 | ㎡당 단가 | 거래량 |",
        "|------|--------|--------|-----------|--------|",
    ]
    for c in comparisons:
        lines.append(
            f"| {c['region']} | {_format_price(c['avg_price'])} "
            f"| {_format_price(c['median_price'])} "
            f"| {_format_price(c['price_per_sqm'])}/㎡ | {c['count']}건 |"
        )
    return "\n".join(lines)


def format_json(data: Any) -> str:
    """JSON 형식으로 포맷팅."""
    return json.dumps(data, ensure_ascii=False, indent=2)


def _format_price(price_10k_won: int | float) -> str:
    """만원 단위 금액을 읽기 쉬운 형태로 변환."""
    price_10k_won = int(price_10k_won)
    if price_10k_won <= 0:
        return "0"
    billion = price_10k_won // 10000
    remainder = price_10k_won % 10000
    if billion > 0 and remainder > 0:
        return f"{billion}억 {remainder:,}만"
    elif billion > 0:
        return f"{billion}억"
    return f"{price_10k_won:,}만"
