"""조회 도구 (매매, 전월세)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from src.api.client import fetch_apt_rent, fetch_apt_trade, generate_year_months
from src.utils.formatter import (
    format_json,
    format_rent_markdown,
    format_trade_markdown,
)
from src.utils.region import get_region_code, search_region

KST = timezone(timedelta(hours=9))


def _resolve_region(region: str) -> tuple[str, str]:
    """지역명을 코드로 변환. 실패 시 에러 메시지 포함 예외 발생."""
    result = get_region_code(region)
    if result is not None:
        return result

    matches = search_region(region)
    if not matches:
        raise ValueError(
            f"'{region}'에 해당하는 지역을 찾을 수 없습니다. "
            "realestate_get_region_code 도구로 정확한 지역명을 확인하세요."
        )
    if len(matches) > 1:
        candidates = "\n".join(f"  - {m}" for m in matches[:10])
        raise ValueError(
            f"'{region}'에 해당하는 지역이 {len(matches)}개 있습니다:\n{candidates}\n"
            "정확한 시군구명을 입력해주세요."
        )
    return matches[0].code, f"{matches[0].sido} {matches[0].sigungu}"


def _filter_trades(
    trades: list[dict],
    apt_name: str | None = None,
    min_area: float | None = None,
    max_area: float | None = None,
) -> list[dict]:
    """거래 목록을 필터링한다."""
    result = trades
    if apt_name:
        result = [t for t in result if apt_name in t.get("apt_name", "")]
    if min_area is not None:
        result = [t for t in result if t.get("area_sqm", 0) >= min_area]
    if max_area is not None:
        result = [t for t in result if t.get("area_sqm", 0) <= max_area]
    return result


async def search_apt_trade(
    region: str,
    year_month: str | None = None,
    start_year_month: str | None = None,
    end_year_month: str | None = None,
    apt_name: str | None = None,
    min_area: float | None = None,
    max_area: float | None = None,
    response_format: str = "markdown",
) -> str:
    """특정 지역·기간의 아파트 매매 실거래가를 조회한다."""
    code, region_name = _resolve_region(region)

    # 기간 결정
    if year_month:
        months = [year_month]
    elif start_year_month and end_year_month:
        months = generate_year_months(start_year_month, end_year_month)
    else:
        # 기본: 최근 3개월
        now = datetime.now(KST)
        months = []
        for i in range(3):
            d = now - timedelta(days=30 * i)
            months.append(d.strftime("%Y%m"))
        months.reverse()

    # 병렬 API 호출
    tasks = [fetch_apt_trade(code, ym) for ym in months]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_trades: list[dict] = []
    for r in results:
        if isinstance(r, Exception):
            continue
        all_trades.extend(r)

    # 필터링
    all_trades = _filter_trades(all_trades, apt_name, min_area, max_area)

    # 가격 내림차순 정렬
    all_trades.sort(key=lambda t: t.get("price_10k_won", 0), reverse=True)

    if not all_trades:
        return "해당 기간에 거래 데이터가 없습니다. 기간을 넓히거나 다른 지역을 조회해보세요."

    if response_format == "json":
        return format_json(
            {
                "region": region_name,
                "region_code": code,
                "year_months": months,
                "total_count": len(all_trades),
                "trades": all_trades,
            }
        )

    # 월별로 그룹핑하여 Markdown 출력
    parts = []
    for ym in months:
        month_trades = [
            t
            for t in all_trades
            if f"{t.get('year', 0)}{t.get('month', 0):02d}" == ym
        ]
        if month_trades:
            parts.append(
                format_trade_markdown(region_name, ym, month_trades, len(month_trades))
            )

    return "\n\n---\n\n".join(parts) if parts else f"총 {len(all_trades)}건의 거래가 조회되었습니다."


async def search_apt_rent(
    region: str,
    year_month: str | None = None,
    start_year_month: str | None = None,
    end_year_month: str | None = None,
    apt_name: str | None = None,
    min_area: float | None = None,
    max_area: float | None = None,
    rent_type: str = "전체",
    response_format: str = "markdown",
) -> str:
    """특정 지역·기간의 아파트 전월세 실거래가를 조회한다."""
    code, region_name = _resolve_region(region)

    if year_month:
        months = [year_month]
    elif start_year_month and end_year_month:
        months = generate_year_months(start_year_month, end_year_month)
    else:
        now = datetime.now(KST)
        months = []
        for i in range(3):
            d = now - timedelta(days=30 * i)
            months.append(d.strftime("%Y%m"))
        months.reverse()

    tasks = [fetch_apt_rent(code, ym) for ym in months]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_rents: list[dict] = []
    for r in results:
        if isinstance(r, Exception):
            continue
        all_rents.extend(r)

    # 필터링
    all_rents = _filter_trades(all_rents, apt_name, min_area, max_area)

    if rent_type == "전세":
        all_rents = [r for r in all_rents if r.get("monthly_rent_10k_won", 0) == 0]
    elif rent_type == "월세":
        all_rents = [r for r in all_rents if r.get("monthly_rent_10k_won", 0) > 0]

    # 보증금 내림차순
    all_rents.sort(key=lambda r: r.get("deposit_10k_won", 0), reverse=True)

    if not all_rents:
        return "해당 기간에 전월세 데이터가 없습니다. 기간을 넓히거나 다른 지역을 조회해보세요."

    if response_format == "json":
        return format_json(
            {
                "region": region_name,
                "region_code": code,
                "year_months": months,
                "total_count": len(all_rents),
                "rents": all_rents,
            }
        )

    parts = []
    for ym in months:
        month_rents = [
            r
            for r in all_rents
            if f"{r.get('year', 0)}{r.get('month', 0):02d}" == ym
        ]
        if month_rents:
            parts.append(
                format_rent_markdown(region_name, ym, month_rents, len(month_rents))
            )

    return "\n\n---\n\n".join(parts) if parts else f"총 {len(all_rents)}건의 전월세 거래가 조회되었습니다."
