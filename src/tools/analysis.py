"""분석 도구 (추이, 비교, 전세가율)."""

from __future__ import annotations

import asyncio
import statistics
from datetime import datetime, timedelta, timezone

import pandas as pd

from src.api.client import fetch_apt_rent, fetch_apt_trade, generate_year_months
from src.tools.search import _resolve_region
from src.utils.formatter import (
    format_comparison_markdown,
    format_json,
    format_trend_markdown,
)

KST = timezone(timedelta(hours=9))


def _parse_area_range(area_range: str | None) -> tuple[float | None, float | None]:
    """면적 범위 문자열을 파싱. 예: "59-84" -> (59.0, 84.0)"""
    if not area_range:
        return None, None
    parts = area_range.split("-")
    if len(parts) == 2:
        try:
            return float(parts[0]), float(parts[1])
        except ValueError:
            pass
    return None, None


async def analyze_price_trend(
    region: str,
    start_year_month: str,
    end_year_month: str,
    apt_name: str | None = None,
    area_range: str | None = None,
    response_format: str = "markdown",
) -> str:
    """특정 지역/단지의 시세 추이를 분석한다."""
    code, region_name = _resolve_region(region)
    months = generate_year_months(start_year_month, end_year_month)
    min_area, max_area = _parse_area_range(area_range)

    # 병렬 API 호출
    tasks = [fetch_apt_trade(code, ym) for ym in months]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_trades: list[dict] = []
    for r in results:
        if isinstance(r, Exception):
            continue
        all_trades.extend(r)

    # 필터링
    if apt_name:
        all_trades = [t for t in all_trades if apt_name in t.get("apt_name", "")]
    if min_area is not None:
        all_trades = [t for t in all_trades if t.get("area_sqm", 0) >= min_area]
    if max_area is not None:
        all_trades = [t for t in all_trades if t.get("area_sqm", 0) <= max_area]

    if not all_trades:
        return "해당 기간에 거래 데이터가 없습니다."

    # pandas DataFrame으로 변환
    df = pd.DataFrame(all_trades)
    df["year_month"] = df.apply(
        lambda r: f"{r['year']}{r['month']:02d}", axis=1
    )

    # 월별 통계
    monthly = (
        df.groupby("year_month")["price_10k_won"]
        .agg(["mean", "median", "max", "min", "count"])
        .reset_index()
    )
    monthly.columns = ["year_month", "avg_price", "median_price", "max_price", "min_price", "count"]
    monthly = monthly.sort_values("year_month")

    # 3개월 이동평균
    monthly["ma3"] = monthly["avg_price"].rolling(3).mean()

    # 전월 대비 변동률
    monthly["mom_change"] = monthly["avg_price"].pct_change() * 100

    monthly_stats = []
    for _, row in monthly.iterrows():
        stat = {
            "year_month": row["year_month"],
            "avg_price": int(row["avg_price"]),
            "median_price": int(row["median_price"]),
            "max_price": int(row["max_price"]),
            "min_price": int(row["min_price"]),
            "count": int(row["count"]),
            "ma3": int(row["ma3"]) if pd.notna(row["ma3"]) else None,
            "mom_change": round(row["mom_change"], 1) if pd.notna(row["mom_change"]) else None,
        }
        monthly_stats.append(stat)

    # 전체 요약
    first_avg = monthly.iloc[0]["avg_price"]
    last_avg = monthly.iloc[-1]["avg_price"]
    total_change_pct = ((last_avg - first_avg) / first_avg * 100) if first_avg > 0 else 0
    num_months = len(monthly)
    annualized = (total_change_pct / num_months * 12) if num_months > 0 else 0

    summary = {
        "total_change_pct": round(total_change_pct, 1),
        "annualized_return": round(annualized, 1),
        "total_count": int(monthly["count"].sum()),
        "period_months": num_months,
    }

    if response_format == "json":
        return format_json(
            {
                "region": region_name,
                "region_code": code,
                "apt_name": apt_name,
                "period": f"{start_year_month}-{end_year_month}",
                "monthly_stats": monthly_stats,
                "summary": summary,
            }
        )

    return format_trend_markdown(
        region_name, start_year_month, end_year_month, monthly_stats, summary, apt_name
    )


async def compare_regions(
    regions: list[str],
    year_month: str,
    area_range: str | None = None,
    response_format: str = "markdown",
) -> str:
    """2개 이상 지역의 시세를 비교 분석한다."""
    if len(regions) < 2:
        return "비교하려면 최소 2개 지역이 필요합니다."
    if len(regions) > 5:
        return "최대 5개 지역까지 비교 가능합니다."

    min_area, max_area = _parse_area_range(area_range)

    # 지역 코드 변환 + 데이터 조회
    region_info = []
    for r in regions:
        code, name = _resolve_region(r)
        region_info.append((code, name))

    tasks = [fetch_apt_trade(code, year_month) for code, _ in region_info]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    comparisons = []
    for i, (code, name) in enumerate(region_info):
        r = results[i]
        if isinstance(r, Exception):
            comparisons.append(
                {
                    "region": name,
                    "avg_price": 0,
                    "median_price": 0,
                    "price_per_sqm": 0,
                    "count": 0,
                    "error": str(r),
                }
            )
            continue

        trades = r
        if min_area is not None:
            trades = [t for t in trades if t.get("area_sqm", 0) >= min_area]
        if max_area is not None:
            trades = [t for t in trades if t.get("area_sqm", 0) <= max_area]

        if not trades:
            comparisons.append(
                {
                    "region": name,
                    "avg_price": 0,
                    "median_price": 0,
                    "price_per_sqm": 0,
                    "count": 0,
                }
            )
            continue

        prices = [t["price_10k_won"] for t in trades]
        areas = [t["area_sqm"] for t in trades if t["area_sqm"] > 0]
        avg_price = int(statistics.mean(prices))
        median_price = int(statistics.median(prices))
        total_price = sum(prices)
        total_area = sum(areas) if areas else 1
        price_per_sqm = int(total_price / total_area)

        comparisons.append(
            {
                "region": name,
                "avg_price": avg_price,
                "median_price": median_price,
                "price_per_sqm": price_per_sqm,
                "count": len(trades),
            }
        )

    if response_format == "json":
        return format_json(
            {"year_month": year_month, "comparisons": comparisons}
        )

    return format_comparison_markdown(year_month, comparisons)


async def analyze_rent_ratio(
    region: str,
    year_month: str,
    apt_name: str | None = None,
    response_format: str = "markdown",
) -> str:
    """매매가 대비 전세가율을 분석한다."""
    code, region_name = _resolve_region(region)

    # 매매 + 전월세 병렬 조회
    trade_task = fetch_apt_trade(code, year_month)
    rent_task = fetch_apt_rent(code, year_month)
    trade_data, rent_data = await asyncio.gather(trade_task, rent_task)

    if apt_name:
        trade_data = [t for t in trade_data if apt_name in t.get("apt_name", "")]
        rent_data = [r for r in rent_data if apt_name in r.get("apt_name", "")]

    # 전세만 필터
    jeonse_data = [r for r in rent_data if r.get("monthly_rent_10k_won", 0) == 0]

    if not trade_data or not jeonse_data:
        return "매매 또는 전세 데이터가 부족하여 전세가율을 산출할 수 없습니다."

    # 아파트명+면적대 기준 매칭
    trade_avg: dict[str, list[int]] = {}
    for t in trade_data:
        key = f"{t['apt_name']}_{int(t['area_sqm'])}"
        trade_avg.setdefault(key, []).append(t["price_10k_won"])

    jeonse_avg: dict[str, list[int]] = {}
    for r in jeonse_data:
        key = f"{r['apt_name']}_{int(r['area_sqm'])}"
        jeonse_avg.setdefault(key, []).append(r["deposit_10k_won"])

    # 매칭되는 키들의 전세가율 계산
    ratios = []
    matched_details = []
    for key in set(trade_avg.keys()) & set(jeonse_avg.keys()):
        avg_trade = statistics.mean(trade_avg[key])
        avg_jeonse = statistics.mean(jeonse_avg[key])
        if avg_trade > 0:
            ratio = avg_jeonse / avg_trade * 100
            ratios.append(ratio)
            parts = key.rsplit("_", 1)
            matched_details.append(
                {
                    "apt_name": parts[0],
                    "area_sqm": int(parts[1]) if len(parts) > 1 else 0,
                    "avg_trade_price": int(avg_trade),
                    "avg_jeonse_price": int(avg_jeonse),
                    "rent_ratio": round(ratio, 1),
                    "gap_price": int(avg_trade - avg_jeonse),
                }
            )

    if not ratios:
        # 매칭 안되면 전체 평균으로 산출
        avg_trade_all = statistics.mean([t["price_10k_won"] for t in trade_data])
        avg_jeonse_all = statistics.mean([r["deposit_10k_won"] for r in jeonse_data])
        overall_ratio = avg_jeonse_all / avg_trade_all * 100 if avg_trade_all > 0 else 0
        result_data = {
            "region": region_name,
            "year_month": year_month,
            "method": "전체 평균 기준 (단지별 매칭 불가)",
            "avg_trade_price": int(avg_trade_all),
            "avg_jeonse_price": int(avg_jeonse_all),
            "rent_ratio": round(overall_ratio, 1),
            "gap_price": int(avg_trade_all - avg_jeonse_all),
            "trade_count": len(trade_data),
            "jeonse_count": len(jeonse_data),
        }
    else:
        overall_ratio = statistics.mean(ratios)
        avg_trade_all = statistics.mean([t["price_10k_won"] for t in trade_data])
        avg_jeonse_all = statistics.mean([r["deposit_10k_won"] for r in jeonse_data])
        result_data = {
            "region": region_name,
            "year_month": year_month,
            "method": "단지별 매칭 기준",
            "rent_ratio": round(overall_ratio, 1),
            "avg_trade_price": int(avg_trade_all),
            "avg_jeonse_price": int(avg_jeonse_all),
            "gap_price": int(avg_trade_all - avg_jeonse_all),
            "trade_count": len(trade_data),
            "jeonse_count": len(jeonse_data),
            "matched_count": len(matched_details),
            "details": sorted(matched_details, key=lambda x: x["rent_ratio"], reverse=True)[:10],
        }

    if response_format == "json":
        return format_json(result_data)

    # Markdown
    from src.utils.formatter import _format_price

    ym_display = f"{year_month[:4]}년 {int(year_month[4:])}월"
    title = f"{region_name}"
    if apt_name:
        title += f" {apt_name}"

    lines = [
        f"## {title} 전세가율 분석 ({ym_display})",
        "",
        f"- **전세가율**: {result_data['rent_ratio']:.1f}%",
        f"- 매매 평균가: {_format_price(result_data['avg_trade_price'])}",
        f"- 전세 평균가: {_format_price(result_data['avg_jeonse_price'])}",
        f"- 갭투자 금액: {_format_price(result_data['gap_price'])}",
        f"- 매매 거래: {result_data['trade_count']}건 / 전세 거래: {result_data['jeonse_count']}건",
        f"- 산출 방식: {result_data['method']}",
    ]

    if "details" in result_data and result_data["details"]:
        lines.extend(
            [
                "",
                "### 단지별 전세가율 (상위 10)",
                "",
                "| 아파트 | 면적 | 매매 평균 | 전세 평균 | 전세가율 | 갭 |",
                "|--------|------|-----------|-----------|----------|-----|",
            ]
        )
        for d in result_data["details"]:
            lines.append(
                f"| {d['apt_name']} | {d['area_sqm']}㎡ "
                f"| {_format_price(d['avg_trade_price'])} "
                f"| {_format_price(d['avg_jeonse_price'])} "
                f"| {d['rent_ratio']:.1f}% "
                f"| {_format_price(d['gap_price'])} |"
            )

    return "\n".join(lines)
