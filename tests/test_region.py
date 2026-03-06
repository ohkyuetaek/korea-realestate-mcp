"""법정동 코드 퍼지 매칭 테스트."""

from src.utils.region import get_region_code, get_region_name, search_region


def test_exact_match():
    """정확한 시군구명 매칭."""
    matches = search_region("강남구")
    assert len(matches) == 1
    assert matches[0].code == "11680"
    assert "서울" in matches[0].sido


def test_partial_match():
    """부분 문자열 매칭."""
    matches = search_region("분당")
    assert len(matches) >= 1
    codes = [m.code for m in matches]
    assert "41135" in codes  # 성남시 분당구


def test_sido_sigungu_combo():
    """시도 + 시군구 조합 매칭."""
    matches = search_region("서울 강남")
    assert len(matches) >= 1
    assert any(m.code == "11680" for m in matches)


def test_get_region_code_single():
    """단일 매칭 시 코드 반환."""
    result = get_region_code("강남구")
    assert result is not None
    code, name = result
    assert code == "11680"


def test_get_region_code_ambiguous():
    """다중 매칭 시 None 반환."""
    result = get_region_code("중구")
    # 중구는 서울, 부산, 대구, 인천 등에 존재
    assert result is None


def test_get_region_name():
    """코드로 지역명 조회."""
    name = get_region_name("11680")
    assert name is not None
    assert "강남구" in name


def test_no_match():
    """매칭 없는 경우."""
    matches = search_region("존재하지않는지역")
    assert len(matches) == 0


def test_multiple_cities_gu():
    """여러 도시에 있는 구명 검색."""
    matches = search_region("서구")
    assert len(matches) >= 3  # 부산, 대구, 인천, 대전, 광주 등


def test_gyeonggi_specific():
    """경기도 세부 지역 매칭."""
    matches = search_region("수원 영통")
    assert len(matches) >= 1
    assert any("영통" in m.sigungu for m in matches)
