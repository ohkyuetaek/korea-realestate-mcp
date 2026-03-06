"""API 응답 파싱 모델."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AptTradeItem(BaseModel):
    """아파트 매매 실거래 항목."""

    apt_name: str = Field(alias="아파트", default="")
    price_10k_won: int = Field(default=0)
    area_sqm: float = Field(alias="전용면적", default=0.0)
    floor: int = Field(alias="층", default=0)
    built_year: int = Field(alias="건축년도", default=0)
    year: int = Field(alias="년", default=0)
    month: int = Field(alias="월", default=0)
    day: int = Field(alias="일", default=0)
    dong: str = Field(alias="법정동", default="")
    jibun: str = Field(alias="지번", default="")
    region_code: str = Field(alias="지역코드", default="")
    cancel_yn: str = Field(alias="해제여부", default="")
    trade_type: str = Field(alias="거래유형", default="")

    model_config = {"populate_by_name": True}

    @property
    def trade_date(self) -> str:
        return f"{self.year}-{self.month:02d}-{self.day:02d}"

    @property
    def price_text(self) -> str:
        billion = self.price_10k_won // 10000
        remainder = self.price_10k_won % 10000
        if billion > 0 and remainder > 0:
            return f"{billion}억 {remainder:,}만"
        elif billion > 0:
            return f"{billion}억"
        return f"{self.price_10k_won:,}만"


class AptRentItem(BaseModel):
    """아파트 전월세 실거래 항목."""

    apt_name: str = Field(alias="아파트", default="")
    deposit_10k_won: int = Field(default=0)
    monthly_rent_10k_won: int = Field(default=0)
    area_sqm: float = Field(alias="전용면적", default=0.0)
    floor: int = Field(alias="층", default=0)
    built_year: int = Field(alias="건축년도", default=0)
    year: int = Field(alias="년", default=0)
    month: int = Field(alias="월", default=0)
    day: int = Field(alias="일", default=0)
    dong: str = Field(alias="법정동", default="")
    region_code: str = Field(alias="지역코드", default="")
    contract_period: str = Field(alias="계약기간", default="")
    contract_type: str = Field(alias="갱신요구권사용", default="")

    model_config = {"populate_by_name": True}

    @property
    def trade_date(self) -> str:
        return f"{self.year}-{self.month:02d}-{self.day:02d}"

    @property
    def rent_type(self) -> str:
        return "월세" if self.monthly_rent_10k_won > 0 else "전세"

    @property
    def deposit_text(self) -> str:
        billion = self.deposit_10k_won // 10000
        remainder = self.deposit_10k_won % 10000
        if billion > 0 and remainder > 0:
            return f"{billion}억 {remainder:,}만"
        elif billion > 0:
            return f"{billion}억"
        return f"{self.deposit_10k_won:,}만"
