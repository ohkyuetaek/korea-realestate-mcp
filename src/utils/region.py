"""법정동 코드 퍼지 매칭."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

_DATA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "bdong_code.json",
)

_BDONG_DATA: dict[str, dict[str, str]] | None = None


def _load_data() -> dict[str, dict[str, str]]:
    global _BDONG_DATA
    if _BDONG_DATA is None:
        with open(_DATA_PATH, encoding="utf-8") as f:
            _BDONG_DATA = json.load(f)
    return _BDONG_DATA


@dataclass
class RegionMatch:
    sido: str
    sigungu: str
    code: str

    def __str__(self) -> str:
        return f"{self.sido} {self.sigungu} ({self.code})"


def search_region(query: str) -> list[RegionMatch]:
    """지역명으로 법정동 코드를 검색한다. 퍼지 매칭 지원."""
    data = _load_data()
    query = query.strip()
    results: list[RegionMatch] = []

    # 1. 정확히 일치하는 시군구명
    for sido, sigungu_map in data.items():
        for sigungu, code in sigungu_map.items():
            if sigungu == query:
                results.append(RegionMatch(sido=sido, sigungu=sigungu, code=code))

    if results:
        return results

    # 2. 부분 문자열 매칭
    for sido, sigungu_map in data.items():
        for sigungu, code in sigungu_map.items():
            if query in sigungu or query in sido:
                results.append(RegionMatch(sido=sido, sigungu=sigungu, code=code))

    if results:
        return results

    # 3. 시도명 + 시군구명 조합 매칭 (예: "서울 강남")
    parts = query.split()
    if len(parts) >= 2:
        sido_query = parts[0]
        sigungu_query = " ".join(parts[1:])
        for sido, sigungu_map in data.items():
            if sido_query in sido:
                for sigungu, code in sigungu_map.items():
                    if sigungu_query in sigungu:
                        results.append(
                            RegionMatch(sido=sido, sigungu=sigungu, code=code)
                        )

    if results:
        return results

    # 4. 유사도 기반 추천 (단순 문자 포함)
    for sido, sigungu_map in data.items():
        for sigungu, code in sigungu_map.items():
            combined = f"{sido} {sigungu}"
            if any(c in combined for c in query if c.strip()):
                score = sum(1 for c in query if c in combined)
                if score >= len(query) * 0.5:
                    results.append(
                        RegionMatch(sido=sido, sigungu=sigungu, code=code)
                    )

    return results[:10]


def get_region_code(query: str) -> tuple[str, str] | None:
    """지역명으로 단일 법정동 코드를 반환한다. 매칭 실패 시 None."""
    matches = search_region(query)
    if len(matches) == 1:
        return matches[0].code, f"{matches[0].sido} {matches[0].sigungu}"
    return None


def get_region_name(code: str) -> str | None:
    """법정동 코드로 지역명을 반환한다."""
    data = _load_data()
    for sido, sigungu_map in data.items():
        for sigungu, c in sigungu_map.items():
            if c == code:
                return f"{sido} {sigungu}"
    return None
