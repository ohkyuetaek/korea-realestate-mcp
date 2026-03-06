"""공공데이터 API httpx 클라이언트."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import httpx

from src.cache.sqlite_cache import cache_get, cache_set

KST = timezone(timedelta(hours=9))

BASE_URL = "http://openapi.molit.go.kr"

ENDPOINTS = {
    "trade": "/OpenAPI_ToolInstall498/service/rest/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade",
    "trade_detail": "/OpenAPI_ToolInstall498/service/rest/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev",
    "rent": "/OpenAPI_ToolInstall498/service/rest/RTMSDataSvcAptRent/getRTMSDataSvcAptRent",
}

# 24시간 (초)
TTL_CURRENT_MONTH = 86400
TTL_PAST = -1  # 무한


def _get_api_key() -> str:
    key = os.environ.get("PUBLIC_DATA_API_KEY", "")
    if not key:
        raise ValueError(
            "PUBLIC_DATA_API_KEY 환경 변수가 설정되지 않았습니다. "
            "공공데이터포털에서 서비스 키를 발급받으세요: https://data.go.kr"
        )
    return key


def _parse_xml_items(xml_text: str) -> list[dict]:
    """XML 응답에서 item 목록을 파싱한다."""
    root = ET.fromstring(xml_text)

    # 에러 체크
    result_code = root.findtext(".//resultCode")
    if result_code and result_code != "00":
        result_msg = root.findtext(".//resultMsg", "알 수 없는 오류")
        raise ValueError(f"API 오류 ({result_code}): {result_msg}")

    items = root.findall(".//item")
    result = []
    for item in items:
        row: dict = {}
        for child in item:
            text = child.text.strip() if child.text else ""
            row[child.tag] = text
        result.append(row)
    return result


def _normalize_trade_item(raw: dict) -> dict:
    """매매 거래 원시 데이터를 정규화한다."""
    price_str = raw.get("거래금액", "0").strip().replace(",", "")
    try:
        price = int(price_str)
    except ValueError:
        price = 0

    try:
        area = float(raw.get("전용면적", "0").strip())
    except ValueError:
        area = 0.0

    try:
        floor_val = int(raw.get("층", "0").strip())
    except ValueError:
        floor_val = 0

    try:
        built = int(raw.get("건축년도", "0").strip())
    except ValueError:
        built = 0

    try:
        year = int(raw.get("년", "0").strip())
    except ValueError:
        year = 0

    try:
        month = int(raw.get("월", "0").strip())
    except ValueError:
        month = 0

    try:
        day = int(raw.get("일", "0").strip())
    except ValueError:
        day = 0

    return {
        "apt_name": raw.get("아파트", "").strip(),
        "price_10k_won": price,
        "area_sqm": area,
        "floor": floor_val,
        "built_year": built,
        "year": year,
        "month": month,
        "day": day,
        "dong": raw.get("법정동", "").strip(),
        "jibun": raw.get("지번", "").strip(),
        "region_code": raw.get("지역코드", "").strip(),
        "cancel_yn": raw.get("해제여부", "").strip(),
        "trade_type": raw.get("거래유형", "").strip(),
    }


def _normalize_rent_item(raw: dict) -> dict:
    """전월세 거래 원시 데이터를 정규화한다."""
    deposit_str = raw.get("보증금액", "0").strip().replace(",", "")
    try:
        deposit = int(deposit_str)
    except ValueError:
        deposit = 0

    monthly_str = raw.get("월세금액", "0").strip().replace(",", "")
    try:
        monthly = int(monthly_str)
    except ValueError:
        monthly = 0

    try:
        area = float(raw.get("전용면적", "0").strip())
    except ValueError:
        area = 0.0

    try:
        floor_val = int(raw.get("층", "0").strip())
    except ValueError:
        floor_val = 0

    try:
        built = int(raw.get("건축년도", "0").strip())
    except ValueError:
        built = 0

    try:
        year = int(raw.get("년", "0").strip())
    except ValueError:
        year = 0

    try:
        month = int(raw.get("월", "0").strip())
    except ValueError:
        month = 0

    try:
        day = int(raw.get("일", "0").strip())
    except ValueError:
        day = 0

    return {
        "apt_name": raw.get("아파트", "").strip(),
        "deposit_10k_won": deposit,
        "monthly_rent_10k_won": monthly,
        "area_sqm": area,
        "floor": floor_val,
        "built_year": built,
        "year": year,
        "month": month,
        "day": day,
        "dong": raw.get("법정동", "").strip(),
        "region_code": raw.get("지역코드", "").strip(),
        "contract_period": raw.get("계약기간", "").strip(),
        "contract_type": raw.get("갱신요구권사용", "").strip(),
    }


def _get_ttl(year_month: str) -> int:
    """년월에 따른 TTL을 결정한다."""
    now = datetime.now(KST)
    current_ym = now.strftime("%Y%m")
    if year_month >= current_ym:
        return TTL_CURRENT_MONTH
    return TTL_PAST


async def fetch_apt_trade(
    region_code: str, year_month: str, page: int = 1, num_rows: int = 1000
) -> list[dict]:
    """아파트 매매 실거래가를 조회한다."""
    cache_key = f"{region_code}:trade:{year_month}:{page}"
    cached = await cache_get(cache_key)
    if cached is not None:
        return cached

    api_key = _get_api_key()
    params = {
        "serviceKey": api_key,
        "LAWD_CD": region_code,
        "DEAL_YMD": year_month,
        "pageNo": str(page),
        "numOfRows": str(num_rows),
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(BASE_URL + ENDPOINTS["trade"], params=params)
        resp.raise_for_status()

    raw_items = _parse_xml_items(resp.text)
    items = [_normalize_trade_item(r) for r in raw_items]

    ttl = _get_ttl(year_month)
    await cache_set(cache_key, items, ttl)
    return items


async def fetch_apt_rent(
    region_code: str, year_month: str, page: int = 1, num_rows: int = 1000
) -> list[dict]:
    """아파트 전월세 실거래가를 조회한다."""
    cache_key = f"{region_code}:rent:{year_month}:{page}"
    cached = await cache_get(cache_key)
    if cached is not None:
        return cached

    api_key = _get_api_key()
    params = {
        "serviceKey": api_key,
        "LAWD_CD": region_code,
        "DEAL_YMD": year_month,
        "pageNo": str(page),
        "numOfRows": str(num_rows),
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(BASE_URL + ENDPOINTS["rent"], params=params)
        resp.raise_for_status()

    raw_items = _parse_xml_items(resp.text)
    items = [_normalize_rent_item(r) for r in raw_items]

    ttl = _get_ttl(year_month)
    await cache_set(cache_key, items, ttl)
    return items


def generate_year_months(start_ym: str, end_ym: str) -> list[str]:
    """시작~종료 년월 사이의 모든 년월 목록을 생성한다."""
    result = []
    start_year, start_month = int(start_ym[:4]), int(start_ym[4:])
    end_year, end_month = int(end_ym[:4]), int(end_ym[4:])

    year, month = start_year, start_month
    while (year, month) <= (end_year, end_month):
        result.append(f"{year}{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1
    return result
