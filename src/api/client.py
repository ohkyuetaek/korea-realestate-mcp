"""공공데이터 API httpx 클라이언트."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import httpx

from src.cache.sqlite_cache import cache_get, cache_set

KST = timezone(timedelta(hours=9))

BASE_URL = "https://apis.data.go.kr"

ENDPOINTS = {
    "trade": "/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade",
    "trade_detail": "/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev",
    "rent": "/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent",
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
    if result_code and result_code not in ("00", "000"):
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


def _safe_int(value: str | None, default: int = 0) -> int:
    """문자열을 int로 변환한다. 실패 시 기본값 반환."""
    if not value:
        return default
    try:
        return int(value.strip().replace(",", ""))
    except ValueError:
        return default


def _safe_float(value: str | None, default: float = 0.0) -> float:
    """문자열을 float로 변환한다. 실패 시 기본값 반환."""
    if not value:
        return default
    try:
        return float(value.strip())
    except ValueError:
        return default


def _safe_str(value: str | None) -> str:
    """문자열을 안전하게 strip한다."""
    return value.strip() if value else ""


def _normalize_trade_item(raw: dict) -> dict:
    """매매 거래 원시 데이터를 정규화한다.

    API 응답 필드명: aptNm, dealAmount, excluUseAr, floor, buildYear,
    dealYear, dealMonth, dealDay, umdNm, jibun, sggCd, cdealDay, dealingGbn
    레거시 한국어 필드도 폴백으로 지원한다.
    """
    return {
        "apt_name": _safe_str(raw.get("aptNm") or raw.get("아파트")),
        "price_10k_won": _safe_int(raw.get("dealAmount") or raw.get("거래금액")),
        "area_sqm": _safe_float(raw.get("excluUseAr") or raw.get("전용면적")),
        "floor": _safe_int(raw.get("floor") or raw.get("층")),
        "built_year": _safe_int(raw.get("buildYear") or raw.get("건축년도")),
        "year": _safe_int(raw.get("dealYear") or raw.get("년")),
        "month": _safe_int(raw.get("dealMonth") or raw.get("월")),
        "day": _safe_int(raw.get("dealDay") or raw.get("일")),
        "dong": _safe_str(raw.get("umdNm") or raw.get("법정동")),
        "jibun": _safe_str(raw.get("jibun") or raw.get("지번")),
        "region_code": _safe_str(raw.get("sggCd") or raw.get("지역코드")),
        "cancel_yn": _safe_str(raw.get("cdealDay") or raw.get("해제여부")),
        "trade_type": _safe_str(raw.get("dealingGbn") or raw.get("거래유형")),
    }


def _normalize_rent_item(raw: dict) -> dict:
    """전월세 거래 원시 데이터를 정규화한다.

    API 응답 필드명: aptNm, deposit, monthlyRent, excluUseAr, floor,
    buildYear, dealYear, dealMonth, dealDay, umdNm, sggCd,
    contractTerm, useRRRight
    레거시 한국어 필드도 폴백으로 지원한다.
    """
    return {
        "apt_name": _safe_str(raw.get("aptNm") or raw.get("아파트")),
        "deposit_10k_won": _safe_int(raw.get("deposit") or raw.get("보증금액")),
        "monthly_rent_10k_won": _safe_int(raw.get("monthlyRent") or raw.get("월세금액")),
        "area_sqm": _safe_float(raw.get("excluUseAr") or raw.get("전용면적")),
        "floor": _safe_int(raw.get("floor") or raw.get("층")),
        "built_year": _safe_int(raw.get("buildYear") or raw.get("건축년도")),
        "year": _safe_int(raw.get("dealYear") or raw.get("년")),
        "month": _safe_int(raw.get("dealMonth") or raw.get("월")),
        "day": _safe_int(raw.get("dealDay") or raw.get("일")),
        "dong": _safe_str(raw.get("umdNm") or raw.get("법정동")),
        "region_code": _safe_str(raw.get("sggCd") or raw.get("지역코드")),
        "contract_period": _safe_str(raw.get("contractTerm") or raw.get("계약기간")),
        "contract_type": _safe_str(raw.get("useRRRight") or raw.get("갱신요구권사용")),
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
