"""FastMCP 서버 메인 (진입점)."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from src.tools.analysis import analyze_price_trend, analyze_rent_ratio, compare_regions
from src.tools.search import search_apt_rent, search_apt_trade
from src.tools.utils import get_apt_summary, get_region_code

mcp = FastMCP(
    "korea_realestate_mcp",
    instructions="한국 부동산(아파트) 실거래가 조회·분석 MCP 서버",
)

READONLY_OPEN = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True
)
READONLY_CLOSED = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)


# === 조회 도구 ===


@mcp.tool(annotations=READONLY_OPEN)
async def realestate_search_apt_trade(
    region: str,
    year_month: str | None = None,
    start_year_month: str | None = None,
    end_year_month: str | None = None,
    apt_name: str | None = None,
    min_area: float | None = None,
    max_area: float | None = None,
    response_format: str = "markdown",
) -> str:
    """특정 지역·기간의 아파트 매매 실거래가를 조회한다.

    Args:
        region: 지역명 (예: "강남구", "분당구", "서울 송파구")
        year_month: 특정 년월 "202401" (year_month 또는 start/end 중 하나 필수)
        start_year_month: 기간 시작 "202301"
        end_year_month: 기간 종료 "202312"
        apt_name: 아파트명 필터 (부분 매칭)
        min_area: 최소 전용면적(㎡)
        max_area: 최대 전용면적(㎡)
        response_format: "markdown" (기본) 또는 "json"
    """
    return await search_apt_trade(
        region=region,
        year_month=year_month,
        start_year_month=start_year_month,
        end_year_month=end_year_month,
        apt_name=apt_name,
        min_area=min_area,
        max_area=max_area,
        response_format=response_format,
    )


@mcp.tool(annotations=READONLY_OPEN)
async def realestate_search_apt_rent(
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
    """특정 지역·기간의 아파트 전월세 실거래가를 조회한다.

    Args:
        region: 지역명 (예: "강남구", "분당구", "서울 송파구")
        year_month: 특정 년월 "202401"
        start_year_month: 기간 시작 "202301"
        end_year_month: 기간 종료 "202312"
        apt_name: 아파트명 필터 (부분 매칭)
        min_area: 최소 전용면적(㎡)
        max_area: 최대 전용면적(㎡)
        rent_type: "전세" | "월세" | "전체"(기본)
        response_format: "markdown" (기본) 또는 "json"
    """
    return await search_apt_rent(
        region=region,
        year_month=year_month,
        start_year_month=start_year_month,
        end_year_month=end_year_month,
        apt_name=apt_name,
        min_area=min_area,
        max_area=max_area,
        rent_type=rent_type,
        response_format=response_format,
    )


@mcp.tool(annotations=READONLY_CLOSED)
async def realestate_get_region_code(query: str) -> str:
    """지역명으로 법정동 코드를 조회한다. 퍼지 매칭 지원.

    Args:
        query: 지역명 검색어 (예: "분당", "강남", "수원 영통")
    """
    return await get_region_code(query)


# === 분석 도구 ===


@mcp.tool(annotations=READONLY_OPEN)
async def realestate_analyze_price_trend(
    region: str,
    start_year_month: str,
    end_year_month: str,
    apt_name: str | None = None,
    area_range: str | None = None,
    response_format: str = "markdown",
) -> str:
    """특정 지역 또는 아파트 단지의 시세 추이를 분석한다.

    Args:
        region: 지역명
        start_year_month: 분석 시작 "202301"
        end_year_month: 분석 종료 "202412"
        apt_name: 특정 단지 필터
        area_range: 면적대 필터 "59-84" (㎡ 범위)
        response_format: "markdown" (기본) 또는 "json"
    """
    return await analyze_price_trend(
        region=region,
        start_year_month=start_year_month,
        end_year_month=end_year_month,
        apt_name=apt_name,
        area_range=area_range,
        response_format=response_format,
    )


@mcp.tool(annotations=READONLY_OPEN)
async def realestate_compare_regions(
    regions: list[str],
    year_month: str,
    area_range: str | None = None,
    response_format: str = "markdown",
) -> str:
    """2개 이상 지역의 시세를 비교 분석한다.

    Args:
        regions: 비교할 지역명 목록 (최소 2, 최대 5)
        year_month: 비교 기준 년월
        area_range: 면적대 필터 "59-84"
        response_format: "markdown" (기본) 또는 "json"
    """
    return await compare_regions(
        regions=regions,
        year_month=year_month,
        area_range=area_range,
        response_format=response_format,
    )


@mcp.tool(annotations=READONLY_OPEN)
async def realestate_analyze_rent_ratio(
    region: str,
    year_month: str,
    apt_name: str | None = None,
    response_format: str = "markdown",
) -> str:
    """매매가 대비 전세가율을 분석한다.

    Args:
        region: 지역명
        year_month: 분석 기준 년월
        apt_name: 특정 단지 필터
        response_format: "markdown" (기본) 또는 "json"
    """
    return await analyze_rent_ratio(
        region=region,
        year_month=year_month,
        apt_name=apt_name,
        response_format=response_format,
    )


# === 유틸리티 도구 ===


@mcp.tool(annotations=READONLY_OPEN)
async def realestate_get_apt_summary(
    region: str,
    apt_name: str,
    months: int = 6,
    response_format: str = "markdown",
) -> str:
    """특정 아파트 단지의 종합 요약 정보를 제공한다.

    Args:
        region: 지역명
        apt_name: 아파트명
        months: 최근 N개월 조회 (기본 6, 최대 24)
        response_format: "markdown" (기본) 또는 "json"
    """
    return await get_apt_summary(
        region=region,
        apt_name=apt_name,
        months=months,
        response_format=response_format,
    )


def main():
    """MCP 서버 실행."""
    mcp.run()


if __name__ == "__main__":
    main()
