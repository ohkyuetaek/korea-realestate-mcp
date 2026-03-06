"""유틸리티 도구 (지역코드, 단지요약)."""

from __future__ import annotations

import asyncio
import statistics
from datetime import datetime, timedelta, timezone

from src.api.client import fetch_apt_rent, fetch_apt_trade, generate_year_months
from src.tools.search import _resolve_region
from src.utils.formatter import _format_price, format_json
from src.utils.region import search_region

KST = timezone(timedelta(hours=9))


async def get_region_code(query: str) -> str:
    """지역명으로 법정동 코드를 조회한다."""
    matches = search_region(query)
    if not matches:
        return f"'{query}'에 해당하는 지역을 찾을 수 없습니다."

    lines = [f"## '{query}' 검색 결과", "", f"총 **{len(matches)}개** 지역", ""]
    lines.append("| 시도 | 시군구 | 법정동코드 |")
    lines.append("|------|--------|-----------|")
    for m in matches:
        lines.append(f"| {m.sido} | {m.sigungu} | {m.code} |")

    return "\n".join(lines)


async def get_apt_summary(
    region: str,
    apt_name: str,
    months: int = 6,
    response_format: str = "markdown",
) -> str:
    """특정 아파트 단지의 종합 요약 정보를 제공한다."""
    if months > 24:
        months = 24

    code, region_name = _resolve_region(region)

    # 최근 N개월 기간 계산
    now = datetime.now(KST)
    year_months = []
    for i in range(months):
        d = now - timedelta(days=30 * i)
        year_months.append(d.strftime("%Y%m"))
    year_months.reverse()

    # 매매 + 전월세 병렬 조회
    trade_tasks = [fetch_apt_trade(code, ym) for ym in year_months]
    rent_tasks = [fetch_apt_rent(code, ym) for ym in year_months]
    all_results = await asyncio.gather(
        *trade_tasks, *rent_tasks, return_exceptions=True
    )

    trade_results = all_results[: len(year_months)]
    rent_results = all_results[len(year_months) :]

    # 매매 데이터 수집
    all_trades: list[dict] = []
    for r in trade_results:
        if isinstance(r, Exception):
            continue
        all_trades.extend(r)
    all_trades = [t for t in all_trades if apt_name in t.get("apt_name", "")]

    # 전월세 데이터 수집
    all_rents: list[dict] = []
    for r in rent_results:
        if isinstance(r, Exception):
            continue
        all_rents.extend(r)
    all_rents = [r for r in all_rents if apt_name in r.get("apt_name", "")]

    if not all_trades and not all_rents:
        return f"'{apt_name}'에 대한 거래 데이터가 없습니다."

    # 기본 정보
    built_years = {t["built_year"] for t in all_trades if t.get("built_year")}
    areas = sorted({round(t["area_sqm"], 1) for t in all_trades if t.get("area_sqm", 0) > 0})

    # 면적대별 시세
    area_stats = {}
    for t in all_trades:
        area_key = int(t.get("area_sqm", 0))
        if area_key <= 0:
            continue
        area_stats.setdefault(area_key, []).append(t["price_10k_won"])

    area_summary = []
    for area_key in sorted(area_stats.keys()):
        prices = area_stats[area_key]
        area_summary.append(
            {
                "area_sqm": area_key,
                "avg_price": int(statistics.mean(prices)),
                "max_price": max(prices),
                "min_price": min(prices),
                "count": len(prices),
            }
        )

    # 최근 거래 내역
    recent_trades = sorted(
        all_trades,
        key=lambda t: (t.get("year", 0), t.get("month", 0), t.get("day", 0)),
        reverse=True,
    )[:5]

    # 전세가율
    jeonse_data = [r for r in all_rents if r.get("monthly_rent_10k_won", 0) == 0]
    rent_ratio = None
    if all_trades and jeonse_data:
        avg_trade = statistics.mean([t["price_10k_won"] for t in all_trades])
        avg_jeonse = statistics.mean([r["deposit_10k_won"] for r in jeonse_data])
        if avg_trade > 0:
            rent_ratio = round(avg_jeonse / avg_trade * 100, 1)

    result_data = {
        "region": region_name,
        "apt_name": apt_name,
        "period": f"최근 {months}개월",
        "built_years": sorted(built_years) if built_years else [],
        "main_areas": areas,
        "area_summary": area_summary,
        "recent_trades": recent_trades,
        "trade_count": len(all_trades),
        "rent_count": len(all_rents),
        "rent_ratio": rent_ratio,
    }

    if response_format == "json":
        return format_json(result_data)

    # Markdown
    lines = [
        f"## {region_name} {apt_name} 종합 요약",
        "",
        f"**조회 기간**: 최근 {months}개월",
        "",
    ]

    # 기본 정보
    lines.append("### 기본 정보")
    if built_years:
        lines.append(f"- 건축년도: {', '.join(str(y) for y in sorted(built_years))}")
    if areas:
        lines.append(f"- 주요 면적: {', '.join(f'{a}㎡' for a in areas[:5])}")
    lines.append(f"- 매매 거래: {len(all_trades)}건 / 전월세 거래: {len(all_rents)}건")
    if rent_ratio:
        lines.append(f"- 전세가율: {rent_ratio}%")
    lines.append("")

    # 면적대별 시세
    if area_summary:
        lines.append("### 면적대별 시세")
        lines.append("")
        lines.append("| 면적 | 평균가 | 최고가 | 최저가 | 거래수 |")
        lines.append("|------|--------|--------|--------|--------|")
        for a in area_summary:
            lines.append(
                f"| {a['area_sqm']}㎡ | {_format_price(a['avg_price'])} "
                f"| {_format_price(a['max_price'])} | {_format_price(a['min_price'])} "
                f"| {a['count']}건 |"
            )
        lines.append("")

    # 최근 거래
    if recent_trades:
        lines.append("### 최근 거래 (최대 5건)")
        lines.append("")
        lines.append("| 면적 | 층 | 거래금액 | 거래일 |")
        lines.append("|------|-----|----------|--------|")
        for t in recent_trades:
            lines.append(
                f"| {t.get('area_sqm', 0)}㎡ | {t.get('floor', 0)}층 "
                f"| {_format_price(t['price_10k_won'])} "
                f"| {t.get('year', '')}/{t.get('month', '')}/{t.get('day', '')} |"
            )

    return "\n".join(lines)
