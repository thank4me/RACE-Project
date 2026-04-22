from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, ValidationError


class RaceHeader(BaseModel):
    rc_date: str
    track_code: str
    rc_no: int
    distance: int
    moisture: float
    track_state: Optional[str]
    weather: Optional[str]
    temp: Optional[float] = None
    extra: Dict[str, Any] = Field(default_factory=dict)


class HorseMaster(BaseModel):
    hr_no: str
    hr_name: str
    sex: Optional[str]
    age: int
    origin: Optional[str]
    jk_no: Optional[str] = None
    jk_name: Optional[str] = None
    tr_no: Optional[str] = None
    tr_name: Optional[str] = None
    extra: Dict[str, Any] = Field(default_factory=dict)


class RaceEntry(BaseModel):
    chul_no: int
    hr_no: str
    payload: float
    weight: float
    rating: int
    extra: Dict[str, Any] = Field(default_factory=dict)


class RaceSection(BaseModel):
    s1f_ord: Optional[int] = None
    g1f_ord: Optional[int] = None
    s1f_time: Optional[float] = None
    g1f_time: Optional[float] = None
    extra: Dict[str, Any] = Field(default_factory=dict)


class RaceResult(BaseModel):
    ord: int
    win_odds: float
    plc_odds: float = 0.0
    odds_rank: Optional[int] = None
    finish_time: Optional[float] = None
    standardized_time: Optional[float] = None
    extra: Dict[str, Any] = Field(default_factory=dict)


# Default constants for API parsing
_DEFAULT_INT = 0
_DEFAULT_FLOAT = 0.0
_DEFAULT_STR = ""
_DEFAULT_ORDINAL = 99


class KRARaceResult(BaseModel):
    """[v22.10] 통합 경주 결과 데이터 모델 (Core Architecture)"""

    header: RaceHeader
    horse: HorseMaster
    entry: RaceEntry
    section: RaceSection
    result: RaceResult

    @classmethod
    def from_api_item(cls, item: Dict[str, Any]) -> "KRARaceResult":
        """정제된 API 딕셔너리에서 통합 모델을 생성합니다."""
        try:
            return cls(
                header=cls._parse_header(item),
                horse=cls._parse_horse(item),
                entry=cls._parse_entry(item),
                section=cls._parse_section(item),
                result=cls._parse_result(item),
            )
        except (TypeError, ValueError, ValidationError) as e:
            raise ValueError(f"Failed to create KRARaceResult from API item: {e}") from e

    @staticmethod
    def _parse_header(item: Dict[str, Any]) -> RaceHeader:
        return RaceHeader(
            rc_date=str(item.get("rcDate", _DEFAULT_STR)),
            track_code=str(item.get("meet", _DEFAULT_STR)),
            rc_no=int(item.get("rcNo", _DEFAULT_INT)),
            distance=int(item.get("rcDist", _DEFAULT_INT)),
            moisture=float(item.get("diffUnit", _DEFAULT_FLOAT)),
            track_state=item.get("track"),
            weather=item.get("weather"),
        )

    @staticmethod
    def _parse_horse(item: Dict[str, Any]) -> HorseMaster:
        return HorseMaster(
            hr_no=str(item.get("hrNo", _DEFAULT_STR)),
            hr_name=str(item.get("hrName", _DEFAULT_STR)),
            sex=item.get("sex"),
            age=int(item.get("age", _DEFAULT_INT)),
            origin=item.get("pgmName"),
            jk_no=item.get("jkNo"),
            jk_name=item.get("jkName"),
            tr_no=item.get("trNo"),
            tr_name=item.get("trName"),
        )

    @staticmethod
    def _parse_entry(item: Dict[str, Any]) -> RaceEntry:
        return RaceEntry(
            chul_no=int(item.get("chulNo", _DEFAULT_INT)),
            hr_no=str(item.get("hrNo", _DEFAULT_STR)),
            payload=float(item.get("wgBudam", _DEFAULT_FLOAT)),
            weight=float(item.get("wgHr", _DEFAULT_FLOAT)),
            rating=int(item.get("rating", _DEFAULT_INT)),
        )

    @staticmethod
    def _parse_section(item: Dict[str, Any]) -> RaceSection:
        return RaceSection(
            s1f_ord=item.get("s1fOrd"),
            g1f_ord=item.get("g1fOrd"),
            s1f_time=item.get("s1fTime"),
            g1f_time=item.get("g1fTime"),
        )

    @staticmethod
    def _parse_result(item: Dict[str, Any]) -> RaceResult:
        win_odds = float(item.get("winOdds", _DEFAULT_FLOAT))
        plc_odds = float(item.get("plcOdds", _DEFAULT_FLOAT))
        
        return RaceResult(
            ord=int(item.get("ord", _DEFAULT_ORDINAL)),
            win_odds=win_odds,
            plc_odds=plc_odds,
            odds_rank=item.get("oddsRank"),
            finish_time=item.get("rcTime"),
            extra={
                "est_win_odds": win_odds,
                "est_plc_odds": plc_odds,
            },
        )
