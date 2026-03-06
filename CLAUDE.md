# CLAUDE.md — korea_realestate_mcp

## 프로젝트 개요

한국 부동산(아파트 중심) 실거래가 데이터를 MCP(Model Context Protocol) 서버로 제공하는 Python 프로젝트.
AI 에이전트(Claude Desktop, Cursor, Claude Code 등)가 자연어로 아파트 시세를 조회하고 분석할 수 있도록 한다.

### 왜 이 프로젝트인가

- 부동산 MCP 서버는 현재 **0개** (DART MCP는 4개 이상 존재하는 것과 대조적)
- 국토부 공공데이터 API가 성숙하고 무료
- 부동산은 한국에서 가장 수요 높은 재테크 주제
- 트레이딩 봇과 동일한 아키텍처 패턴 (공공API → 데이터 정제 → 사용자 제공)

---

## 기술 스택

| 항목 | 선택 | 비고 |
|---|---|---|
| 언어 | Python 3.10+ | 기존 스택 활용 |
| MCP 프레임워크 | FastMCP (mcp Python SDK) | `@mcp.tool` 데코레이터 기반 |
| HTTP 클라이언트 | httpx (async) | 공공데이터 API 호출 |
| 입력 검증 | Pydantic v2 | Field 제약조건 + validator |
| 캐시 | SQLite (aiosqlite) | 로컬 영속 캐시 |
| 데이터 처리 | pandas | 시세 분석, 통계 집계 |
| 법정동 코드 | 내장 JSON 매핑 테이블 | PublicDataReader code_bdong() 기반 |
| Transport | stdio (기본) | 로컬 MCP 클라이언트용 |
| 배포 | pip (PyPI) / uvx | `uvx korea-realestate-mcp` 로 실행 가능 목표 |

---

## 서버 설정

### 서버 이름
```
korea_realestate_mcp
```

### 환경 변수
```
PUBLIC_DATA_API_KEY=<공공데이터포털에서 발급받은 서비스 키>
```

### Claude Desktop 설정 예시
```json
{
  "mcpServers": {
    "korea-realestate": {
      "command": "uvx",
      "args": ["korea-realestate-mcp"],
      "env": {
        "PUBLIC_DATA_API_KEY": "<YOUR_API_KEY>"
      }
    }
  }
}
```

---

## 프로젝트 구조

```
korea-realestate-mcp/
├── src/
│   ├── __init__.py
│   ├── server.py              # FastMCP 서버 메인 (진입점)
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── search.py          # 조회 도구 (매매, 전월세)
│   │   ├── analysis.py        # 분석 도구 (추이, 비교, 전세가율)
│   │   └── utils.py           # 유틸리티 도구 (지역코드, 단지요약)
│   ├── api/
│   │   ├── __init__.py
│   │   ├── client.py          # 공공데이터 API httpx 클라이언트
│   │   └── models.py          # API 응답 파싱 모델
│   ├── cache/
│   │   ├── __init__.py
│   │   └── sqlite_cache.py    # SQLite 캐시 레이어
│   ├── data/
│   │   └── bdong_code.json    # 법정동 코드 매핑 테이블
│   └── utils/
│       ├── __init__.py
│       ├── region.py          # 법정동 코드 퍼지 매칭
│       └── formatter.py       # 응답 포맷터 (Markdown / JSON)
├── tests/
│   ├── test_search.py
│   ├── test_analysis.py
│   └── test_cache.py
├── scripts/
│   └── update_bdong_codes.py  # 법정동 코드 테이블 업데이트 스크립트
├── pyproject.toml
├── README.md
├── README_kr.md
├── CLAUDE.md                  # 이 파일
├── LICENSE                    # MIT
└── .env.example
```

---

## API 데이터 소스

### 국토교통부 실거래가 API (공공데이터포털)

모든 API는 동일 패턴: `법정동코드(5자리)` + `계약년월(6자리)` → XML 응답

| API | 엔드포인트 | 서비스ID |
|---|---|---|
| 아파트 매매 실거래가 | `/getRTMSDataSvcAptTrade` | 아파트매매 실거래자료 |
| 아파트 매매 실거래가 상세 | `/getRTMSDataSvcAptTradeDev` | 아파트매매 실거래 상세자료 |
| 아파트 전월세 실거래가 | `/getRTMSDataSvcAptRent` | 아파트 전월세 자료 |

### API 호출 제약
- **인증**: 공공데이터포털 서비스 키 (URL 파라미터)
- **일일 호출 한도**: 운영계정 기준 10,000회/일
- **응답 형식**: XML (파싱 필요)
- **페이징**: `pageNo`, `numOfRows` 파라미터

### API 응답 주요 필드 (아파트 매매)
```
거래금액, 건축년도, 년, 월, 일, 법정동, 아파트, 전용면적,
지번, 지역코드, 층, 해제여부, 해제사유발생일,
등기일자, 매수자, 매도자, 거래유형, 중개사소재지
```

---

## MCP 도구 (Tools) 상세 설계

### 1. 조회 도구

#### `realestate_search_apt_trade`
- **설명**: 특정 지역·기간의 아파트 매매 실거래가를 조회한다
- **annotations**: `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`
- **입력**:
  - `region` (str, 필수): 지역명 (예: "강남구", "분당구", "서울 송파구") — 내부적으로 법정동 코드로 변환
  - `year_month` (str, 선택): 특정 년월 "202401" — year_month 또는 start/end 중 하나 필수
  - `start_year_month` (str, 선택): 기간 시작 "202301"
  - `end_year_month` (str, 선택): 기간 종료 "202312"
  - `apt_name` (str, 선택): 아파트명 필터 (부분 매칭)
  - `min_area` (float, 선택): 최소 전용면적(㎡)
  - `max_area` (float, 선택): 최대 전용면적(㎡)
  - `response_format` (str, 선택): "markdown" (기본) 또는 "json"
- **출력**: 거래 목록 (거래금액, 아파트명, 전용면적, 층, 거래일, 건축년도 등)
- **캐시**: 키 `(지역코드, "trade", 년월)`, 과거 데이터 TTL=무한, 당월 데이터 TTL=24h

#### `realestate_search_apt_rent`
- **설명**: 특정 지역·기간의 아파트 전월세 실거래가를 조회한다
- **annotations**: `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`
- **입력**: `realestate_search_apt_trade`와 동일 구조 + `rent_type` (str, 선택): "전세" | "월세" | "전체"(기본)
- **출력**: 전월세 목록 (보증금, 월세금액, 아파트명, 전용면적, 층, 계약기간 등)
- **캐시**: 키 `(지역코드, "rent", 년월)`, 동일 TTL 정책

#### `realestate_get_region_code`
- **설명**: 지역명으로 법정동 코드를 조회한다. 퍼지 매칭 지원.
- **annotations**: `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`
- **입력**:
  - `query` (str, 필수): 지역명 검색어 (예: "분당", "강남", "수원 영통")
- **출력**: 매칭되는 지역 목록 (시도, 시군구, 법정동코드)
- **캐시**: 불필요 (내장 데이터)

### 2. 분석 도구

#### `realestate_analyze_price_trend`
- **설명**: 특정 지역 또는 아파트 단지의 시세 추이를 분석한다
- **annotations**: `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`
- **입력**:
  - `region` (str, 필수): 지역명
  - `start_year_month` (str, 필수): 분석 시작 "202301"
  - `end_year_month` (str, 필수): 분석 종료 "202412"
  - `apt_name` (str, 선택): 특정 단지 필터
  - `area_range` (str, 선택): 면적대 필터 "59-84" (㎡ 범위)
- **출력**:
  - 월별 통계: 평균가, 중앙값, 최고가, 최저가, 거래량
  - 3개월 이동평균
  - 전월 대비 변동률 (%)
  - 전년 동월 대비 변동률 (%)
  - 분석 기간 전체 요약 (총 변동률, 연환산 수익률)
- **구현**: pandas DataFrame 집계 → 월별 groupby → rolling(3) → pct_change

#### `realestate_compare_regions`
- **설명**: 2개 이상 지역의 시세를 비교 분석한다
- **annotations**: `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`
- **입력**:
  - `regions` (list[str], 필수): 비교할 지역명 목록 (최소 2, 최대 5)
  - `year_month` (str, 필수): 비교 기준 년월
  - `area_range` (str, 선택): 면적대 필터
- **출력**: 지역별 평균가, 중앙값, ㎡당 단가, 거래량 비교 테이블

#### `realestate_analyze_rent_ratio`
- **설명**: 매매가 대비 전세가율을 분석한다
- **annotations**: `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`
- **입력**:
  - `region` (str, 필수): 지역명
  - `year_month` (str, 필수): 분석 기준 년월
  - `apt_name` (str, 선택): 특정 단지 필터
- **출력**: 전세가율 (전세가/매매가 × 100), 매매 평균가, 전세 평균가, 갭투자 금액 추정
- **구현**: 동일 지역·기간의 매매 + 전월세 데이터를 결합하여 아파트명+면적 기준으로 매칭

### 3. 유틸리티 도구

#### `realestate_get_apt_summary`
- **설명**: 특정 아파트 단지의 종합 요약 정보를 제공한다
- **annotations**: `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`
- **입력**:
  - `region` (str, 필수): 지역명
  - `apt_name` (str, 필수): 아파트명
  - `months` (int, 선택): 최근 N개월 조회 (기본 6, 최대 24)
- **출력**:
  - 단지 기본 정보 (건축년도, 주요 면적대)
  - 최근 거래 내역 (최근 5건)
  - 면적대별 현재 시세 (평균, 최고, 최저)
  - 최근 6개월 추이 요약
  - 전세가율 (데이터 있을 경우)

---

## 캐시 설계 (SQLite)

### 테이블 구조
```sql
CREATE TABLE IF NOT EXISTS api_cache (
    cache_key TEXT PRIMARY KEY,   -- "{region_code}:{trade_type}:{year_month}:{page}"
    response_data TEXT NOT NULL,  -- JSON serialized API 응답
    created_at TEXT NOT NULL,     -- ISO 8601
    ttl_seconds INTEGER NOT NULL  -- -1 = 무한 (과거 데이터)
);

CREATE INDEX idx_cache_created ON api_cache(created_at);
```

### TTL 정책
| 데이터 유형 | TTL | 근거 |
|---|---|---|
| 과거 데이터 (현재 월 이전) | 무한 (-1) | 확정 데이터, 변경 없음 |
| 당월 데이터 | 24시간 | 신규 거래 신고 반영 |
| 법정동 코드 | 내장 (캐시 불필요) | JSON 파일, 분기 1회 수동 업데이트 |

### 캐시 키 형식
```
{region_code}:{data_type}:{year_month}:{page_no}
예: 11680:trade:202401:1
```

---

## 법정동 코드 처리

### 내장 매핑 테이블 (`data/bdong_code.json`)
- PublicDataReader `code_bdong()` 함수 출력을 JSON으로 저장
- 구조: `{ "시도명": { "시군구명": "5자리코드" } }`
- 약 250개 시군구

### 퍼지 매칭 로직 (`utils/region.py`)
1. 정확히 일치하는 시군구명 먼저 탐색
2. 부분 문자열 매칭 (예: "분당" → "성남시 분당구")
3. 시도명 + 시군구명 조합 매칭 (예: "서울 강남" → "서울특별시 강남구")
4. 매칭 결과가 2개 이상이면 후보 목록 반환 (사용자/LLM이 선택)
5. 매칭 결과 0개면 유사도 기반 추천 (예: "강남" → "강남구", "강남동" 등)

---

## 응답 포맷

### Markdown (기본)
```markdown
## 강남구 아파트 매매 실거래가 (2024년 1월)

총 **152건** 거래

| 아파트 | 전용면적 | 층 | 거래금액 | 거래일 | 건축년도 |
|--------|----------|-----|----------|--------|----------|
| 래미안대치팰리스 | 84.9㎡ | 12층 | 28억 5,000만 | 1/15 | 2008 |
| ... | ... | ... | ... | ... | ... |

*최근 거래 기준 상위 20건 표시. 전체 데이터는 json 형식으로 요청하세요.*
```

### JSON
```json
{
  "region": "강남구",
  "region_code": "11680",
  "year_month": "202401",
  "total_count": 152,
  "trades": [
    {
      "apt_name": "래미안대치팰리스",
      "area_sqm": 84.9,
      "floor": 12,
      "price_10k_won": 285000,
      "trade_date": "2024-01-15",
      "built_year": 2008
    }
  ]
}
```

---

## 에러 처리

| 에러 상황 | 메시지 | 다음 단계 안내 |
|---|---|---|
| API 키 미설정 | "PUBLIC_DATA_API_KEY 환경 변수가 설정되지 않았습니다" | "공공데이터포털에서 서비스 키를 발급받으세요: https://data.go.kr" |
| 지역명 매칭 실패 | "'{query}'에 해당하는 지역을 찾을 수 없습니다" | "유사한 지역: {후보목록}. realestate_get_region_code 도구로 정확한 지역명을 확인하세요" |
| 지역명 다중 매칭 | "'{query}'에 해당하는 지역이 {n}개 있습니다" | 후보 목록 제시 + "정확한 시군구명을 입력해주세요" |
| API 호출 한도 초과 | "일일 API 호출 한도에 도달했습니다" | "내일 다시 시도하거나, 캐시된 데이터가 있는 기간을 조회해보세요" |
| API 타임아웃 | "공공데이터 API 응답 시간이 초과되었습니다" | "잠시 후 다시 시도해주세요" |
| 데이터 없음 | "해당 기간에 거래 데이터가 없습니다" | "기간을 넓히거나 다른 지역을 조회해보세요" |

---

## 구현 순서

### Phase 1: 기반 인프라
1. 프로젝트 스캐폴딩 (pyproject.toml, 디렉토리 구조)
2. 공공데이터 API 클라이언트 (`api/client.py`) — httpx async, XML 파싱
3. SQLite 캐시 레이어 (`cache/sqlite_cache.py`)
4. 법정동 코드 매핑 + 퍼지 매칭 (`data/bdong_code.json`, `utils/region.py`)

### Phase 2: 조회 도구
5. `realestate_search_apt_trade` 구현 + 테스트
6. `realestate_search_apt_rent` 구현 + 테스트
7. `realestate_get_region_code` 구현 + 테스트
8. 응답 포맷터 (Markdown / JSON)

### Phase 3: 분석 도구
9. `realestate_analyze_price_trend` 구현 + 테스트
10. `realestate_compare_regions` 구현 + 테스트
11. `realestate_analyze_rent_ratio` 구현 + 테스트

### Phase 4: 유틸리티 + 통합
12. `realestate_get_apt_summary` 구현 + 테스트
13. MCP Inspector로 전체 통합 테스트
14. README 작성 (한국어 + 영어)

### Phase 5: 배포
15. PyPI 패키지 배포 (`pip install korea-realestate-mcp`)
16. MCP 디렉토리 등록 (mcpservers.org, mcp.so, PulseMCP)
17. GitHub 리포지토리 공개

---

## 사용 시나리오 예시

```
사용자: "강남구 아파트 최근 시세 알려줘"
→ realestate_search_apt_trade(region="강남구", start_year_month=최근3개월)

사용자: "래미안대치팰리스 84㎡ 시세 추이 보여줘"
→ realestate_analyze_price_trend(region="강남구", apt_name="래미안대치팰리스", area_range="84-85")

사용자: "분당 vs 일산 아파트 가격 비교해줘"
→ realestate_compare_regions(regions=["분당구", "일산동구", "일산서구"], year_month=최근월)

사용자: "분당 전세가율 어때?"
→ realestate_analyze_rent_ratio(region="분당구", year_month=최근월)

사용자: "판교 힐스테이트 종합 정보"
→ realestate_get_apt_summary(region="분당구", apt_name="힐스테이트")
```

---

## 향후 확장 (v2+)

- 오피스텔, 연립다세대, 단독다가구 매매/전월세 추가
- 청약홈 분양 정보 연동
- 시세 예측 (과거 추이 기반 간단 트렌드)
- LLM 기반 투자 의견 생성 (면책 조항 포함)
- Streamable HTTP transport 지원 (원격 서버 배포)
- 등기 정보 연동 (유료 API)

---

## 참고 자료

- 공공데이터포털 실거래가 API: https://www.data.go.kr/data/15126469/openapi.do
- PublicDataReader 라이브러리: https://github.com/WooilJeong/PublicDataReader
- MCP Python SDK: https://github.com/modelcontextprotocol/python-sdk
- FastMCP 문서: Python SDK README 참조
- MCP Best Practices: https://modelcontextprotocol.io