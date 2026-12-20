"""METAR Report Tests."""

# stdlib
from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime, timezone

# library
import pytest

# module
from avwx import static, structs
from avwx.current import metar

# tests
from tests.util import assert_number, assert_timestamp, get_data


def test_repr() -> None:
    """Test type and code in repr string."""
    assert repr(metar.Metar("KMCO")) == "<avwx.Metar code=KMCO>"


@pytest.mark.parametrize(
    ("raw", "wx", "rmk"),
    [
        ("1 2 3 A2992 RMK Hi", ["1", "2", "3", "A2992"], "RMK Hi"),
        ("1 2 3 A2992 Hi", ["1", "2", "3", "A2992"], "Hi"),
        ("1 2 Q0900 NOSIG", ["1", "2", "Q0900"], "NOSIG"),
        ("1 2 3 BLU+ Hello", ["1", "2", "3"], "BLU+ Hello"),
        ("1 2 Q1007 BECMG NSW TEMPO BKN014", ["1", "2", "Q1007"], "BECMG NSW TEMPO BKN014"),
        ("1 2 Q1013 TEMPO FM1500 TSRA", ["1", "2", "Q1013"], "TEMPO FM1500 TSRA"),
        ("1 2 Q1007 RESHRA TEMPO SHRA", ["1", "2", "Q1007"], "RESHRA TEMPO SHRA"),
    ],
)
def test_get_remarks(raw: str, wx: list[str], rmk: str) -> None:
    """Remarks get removed first with the remaining components split into a list."""
    test_wx, test_rmk = metar.get_remarks(raw)
    assert wx == test_wx
    assert rmk == test_rmk


@pytest.mark.parametrize(
    ("wx", "temp", "dew"),
    [
        (["1", "2"], (None,), (None,)),
        (["1", "2", "07/05"], ("07", 7), ("05", 5)),
        (["07/05", "1", "2"], ("07", 7), ("05", 5)),
        (["M05/M10", "1", "2"], ("M05", -5), ("M10", -10)),
        (["///20", "1", "2"], (None,), ("20", 20)),
        (["10///", "1", "2"], ("10", 10), (None,)),
        (["/////", "1", "2"], (None,), (None,)),
        (["XX/01", "1", "2"], (None,), ("01", 1)),
    ],
)
def test_get_temp_and_dew(wx: list[str], temp: tuple, dew: tuple) -> None:
    """Test temperature and dewpoint extraction."""
    ret_wx, ret_temp, ret_dew = metar.get_temp_and_dew(wx)
    assert ret_wx == ["1", "2"]
    assert_number(ret_temp, *temp)
    assert_number(ret_dew, *dew)


def test_not_temp_or_dew() -> None:
    assert metar.get_temp_and_dew(["MX/01"]) == (["MX/01"], None, None)


@pytest.mark.parametrize(
    ("temp", "dew", "rmk", "humidity"),
    [
        (None, None, "", None),
        (12, 5, "", 0.62228),
        (12, 5, "RMK T01230054", 0.62732),
        (None, None, "RMK T00121123", 0.35818),
        (None, 12, "", None),
        (12, None, "", None),
        (12, None, "RMK T12341345", 0.35408),
    ],
)
def test_get_relative_humidity(temp: int | None, dew: int | None, rmk: str, humidity: float | None) -> None:
    """Test calculating relative humidity from available temperatures."""
    units = metar.Units.north_american()
    temp_num = structs.Number("", temp, "") if temp is not None else None
    dew_num = structs.Number("", dew, "") if dew is not None else None
    remarks_info = metar.remarks.parse(rmk)
    value = metar.get_relative_humidity(temp_num, dew_num, remarks_info, units)
    if value is not None:
        value = round(value, 5)
    assert humidity == value


@pytest.mark.parametrize(
    ("text", "alt"),
    [
        ("A2992", (29.92, "two nine point nine two")),
        ("2992", (29.92, "two nine point nine two")),
        ("A3000", (30.00, "three zero point zero zero")),
        ("Q1000", (1000, "one zero zero zero")),
        ("Q.1000", (1000, "one zero zero zero")),
        ("Q0998", (998, "zero nine nine eight")),
        ("Q1000/10", (1000, "one zero zero zero")),
        ("QNH3003INS", (30.03, "three zero point zero three")),
    ],
)
def test_parse_altimeter(text: str, alt: tuple[float, str]) -> None:
    """Test that an atlimiter is correctly parsed into a Number."""
    assert_number(metar.parse_altimeter(text), text, *alt)


@pytest.mark.parametrize("text", [None, "12/10", "RMK", "ABCDE", "15KM", "10SM"])
def test_bad_altimeter(text: str | None) -> None:
    assert metar.parse_altimeter(text) is None


@pytest.mark.parametrize(
    ("version", "wx", "alt", "unit"),
    [
        ("NA", ["1"], (None,), "inHg"),
        ("NA", ["1", "A2992"], ("A2992", 29.92, "two nine point nine two"), "inHg"),
        (
            "NA",
            ["1", "A3000"],
            ("A3000", 30.00, "three zero point zero zero"),
            "inHg",
        ),
        ("NA", ["1", "2992"], ("2992", 29.92, "two nine point nine two"), "inHg"),
        (
            "NA",
            ["1", "A2992", "Q1000"],
            ("A2992", 29.92, "two nine point nine two"),
            "inHg",
        ),
        (
            "NA",
            ["1", "Q1000", "A2992"],
            ("A2992", 29.92, "two nine point nine two"),
            "inHg",
        ),
        ("NA", ["1", "Q1000"], ("Q1000", 1000, "one zero zero zero"), "hPa"),
        ("IN", ["1"], (None,), "hPa"),
        ("IN", ["1", "Q.1000"], ("Q.1000", 1000, "one zero zero zero"), "hPa"),
        ("IN", ["1", "Q1000/10"], ("Q1000/10", 1000, "one zero zero zero"), "hPa"),
        (
            "IN",
            ["1", "A2992", "Q1000"],
            ("Q1000", 1000, "one zero zero zero"),
            "hPa",
        ),
        (
            "IN",
            ["1", "Q1000", "A2992"],
            ("Q1000", 1000, "one zero zero zero"),
            "hPa",
        ),
        ("IN", ["1", "A2992"], ("A2992", 29.92, "two nine point nine two"), "inHg"),
        (
            "IN",
            ["1", "QNH3003INS"],
            ("QNH3003INS", 30.03, "three zero point zero three"),
            "inHg",
        ),
    ],
)
def test_get_altimeter(version: str, wx: list[str], alt: tuple, unit: str) -> None:
    """Test that the correct alimeter item gets removed from the end of the wx list."""
    units = structs.Units(**getattr(static.core, f"{version}_UNITS"))
    ret, ret_alt = metar.get_altimeter(wx, units, version)
    assert ret == ["1"]
    assert_number(ret_alt, *alt)
    assert units.altimeter == unit


@pytest.mark.parametrize(
    ("version", "wx", "remain", "alt"),
    [
        # A bare number before the altimeter is visibility, not a second altimeter
        ("IN", ["1", "2000", "Q1013"], ["1", "2000"], "Q1013"),
        ("NA", ["1", "2000", "A2992"], ["1", "2000"], "A2992"),
        # A lone bare altimeter is still read
        ("NA", ["1", "2992"], ["1"], "2992"),
    ],
)
def test_get_altimeter_leaves_bare_number(version: str, wx: list[str], remain: list[str], alt: str) -> None:
    """Test that a bare number is only read as an altimeter when it is the only one."""
    units = structs.Units(**getattr(static.core, f"{version}_UNITS"))
    ret, ret_alt = metar.get_altimeter(wx, units, version)
    assert ret == remain
    assert ret_alt is not None
    assert ret_alt.repr == alt


@pytest.mark.parametrize(
    ("value", "runway", "vis", "var", "trend"),
    [
        ("R35L/1000", "35L", ("1000", 1000, "one thousand"), None, None),
        ("R06/M0500", "06", ("M0500", None, "less than five hundred"), None, None),
        ("R33/////", "33", None, None, None),
        (
            "R29/A2000",
            "29",
            ("A2000", None, "greater than two thousand"),
            None,
            None,
        ),
        (
            "R09C/P6000D",
            "09C",
            ("P6000", None, "greater than six thousand"),
            None,
            structs.Code("D", "decreasing"),
        ),
        (
            "R36/1600V3000U",
            "36",
            None,
            (("1600", 1600, "one six hundred"), ("3000", 3000, "three thousand")),
            structs.Code("U", "increasing"),
        ),
        (
            "R16/5000VP6000FT/U",
            "16",
            None,
            (
                ("5000", 5000, "five thousand"),
                ("P6000", None, "greater than six thousand"),
            ),
            structs.Code("U", "increasing"),
        ),
        (
            "R16/1400FT/N",
            "16",
            ("1400", 1400, "one four hundred"),
            None,
            structs.Code("N", "no change"),
        ),
        # Garbled values are left empty
        ("R06/P6000FTY", "06", None, None, None),
        ("R02/P2000D050", "02", None, None, None),
    ],
)
def test_parse_runway_visibility(
    value: str,
    runway: str,
    vis: tuple,
    var: tuple | None,
    trend: structs.Code | None,
) -> None:
    """Test parsing runway visibility range values."""
    rvr = metar.parse_runway_visibility(value)
    assert rvr.runway == runway
    if vis is None:
        assert rvr.visibility is None
    else:
        assert_number(rvr.visibility, *vis)
    if var:
        for original, items in zip(rvr.variable_visibility, var, strict=True):
            assert_number(original, *items)
    assert rvr.trend == trend


@pytest.mark.parametrize(
    ("wx", "count"),
    [
        (["1", "2"], 0),
        (["1", "2", "R10/10"], 1),
        (["1", "2", "R02/05", "R34/04"], 2),
    ],
)
def test_get_runway_visibility(wx: list[str], count: int) -> None:
    """Test extracting runway visibility."""
    items, rvr = metar.get_runway_visibility(wx)
    assert items == ["1", "2"]
    assert len(rvr) == count


def test_sanitize() -> None:
    """Test report sanitization."""
    report = "METAR AUTO KJFK 032151ZVRB08KT FEW034BKN250 ? C A V O K RMK TEST"
    clean = "KJFK 032151Z VRB08KT FEW034 BKN250 CAVOK RMK TEST"
    remarks = "RMK TEST"
    data = ["KJFK", "032151Z", "VRB08KT", "FEW034", "BKN250", "CAVOK"]
    sans = structs.Sanitization(["METAR", "AUTO", "?"], {"C A V O K": "CAVOK"}, extra_spaces_needed=True)
    ret_clean, ret_remarks, ret_data, ret_sans = metar.sanitize(report)
    assert clean == ret_clean
    assert remarks == ret_remarks
    assert data == ret_data
    assert sans == ret_sans


def test_parse() -> None:
    """Test returned structs from the parse function."""
    report = "KJFK 032151Z 16008KT 10SM FEW034 FEW130 BKN250 27/23 A3013 RMK AO2 SLP201"
    data, units, sans = metar.parse(report[:4], report)
    assert isinstance(data, structs.MetarData)
    assert isinstance(units, structs.Units)
    assert isinstance(sans, structs.Sanitization)
    assert data.raw == report


def test_parse_awos() -> None:
    """Test an AWOS weather report. Only used for advisory."""
    report = "3J0 140347Z AUTO 05003KT 07/02 RMK ADVISORY A01  $"
    data, units, sans = metar.parse("KJFK", report, use_na=True)
    assert isinstance(data, structs.MetarData)
    assert isinstance(units, structs.Units)
    assert isinstance(sans, structs.Sanitization)
    assert data.raw == report
    assert units.altimeter == "inHg"


OBSERVED = datetime(2026, 12, 17, 10, 50, tzinfo=timezone.utc)


def _trend(remarks: str, observed: datetime | None = OBSERVED) -> list[structs.MetarTrendData]:
    """Parse the trend of a report observed at 171050Z."""
    return metar.parse_trend(remarks, "LSZH", structs.Units.international(), observed)


@pytest.mark.parametrize("remarks", ["", "RERA", "RMK AO2 SLP201", "BLU"])
def test_parse_trend_missing(remarks: str) -> None:
    """Test that remarks without a TREND return no groups."""
    assert _trend(remarks) == []


def test_parse_trend_nosig() -> None:
    """Test that NOSIG is kept as a group, so it differs from a report without a TREND."""
    (trend,) = _trend("NOSIG")
    assert trend.type == "NOSIG"
    assert trend.raw == "NOSIG"
    assert trend.visibility is None
    assert trend.clouds == []
    assert trend.wx_codes == []
    assert trend.other == []


def test_parse_trend_elements() -> None:
    """Test the weather elements of the report in issue #67."""
    (trend,) = _trend("BECMG 3000 BR BKN006")
    assert trend.type == "BECMG"
    assert trend.raw == "BECMG 3000 BR BKN006"
    assert_number(trend.visibility, "3000", 3000)
    assert [code.repr for code in trend.wx_codes] == ["BR"]
    assert [cloud.repr for cloud in trend.clouds] == ["BKN006"]
    assert trend.wind_direction is None
    assert trend.start_time is trend.end_time is trend.at_time is None


def test_parse_trend_wind() -> None:
    """Test a forecast wind change."""
    (trend,) = _trend("TEMPO 25020G38KT")
    assert_number(trend.wind_direction, "250", 250)
    assert_number(trend.wind_speed, "20", 20)
    assert_number(trend.wind_gust, "38", 38)


def test_parse_trend_cavok() -> None:
    """Test that CAVOK is read as the visibility, as in the main report."""
    (trend,) = _trend("BECMG CAVOK")
    assert_number(trend.visibility, "CAVOK", 9999, "ceiling and visibility ok")
    assert trend.other == []


@pytest.mark.parametrize("code", ["NSW", "NSC"])
def test_parse_trend_end_of_weather(code: str) -> None:
    """Test that codes ending the current weather or clouds are not dropped."""
    (trend,) = _trend(f"BECMG {code}")
    assert trend.other == [code]


@pytest.mark.parametrize(
    ("remarks", "raws"),
    [
        ("TEMPO 4000 BECMG SCT004", ["TEMPO 4000", "BECMG SCT004"]),
        ("TEMPO 25020G38KT TEMPO FM1130 SHRA", ["TEMPO 25020G38KT", "TEMPO FM1130 SHRA"]),
        # Recent weather comes before the trend
        ("RESHRA TEMPO SHRA", ["TEMPO SHRA"]),
        # Remarks after the trend are not part of it
        ("BECMG BKN006 RMK TEMPO BKN014", ["BECMG BKN006"]),
        # Older reports after the first one are not part of it
        ("TEMPO BKN014 LSZH 250520Z 04011KT 9999 Q1018 NOSIG", ["TEMPO BKN014"]),
    ],
)
def test_parse_trend_groups(remarks: str, raws: list[str]) -> None:
    """Test where each group starts and ends."""
    assert [trend.raw for trend in _trend(remarks)] == raws


@pytest.mark.parametrize(
    ("remarks", "start", "end", "at"),
    [
        ("BECMG FM1100 9999", "1100", "", ""),
        ("BECMG TL1230 9999", "", "1230", ""),
        ("TEMPO FM1100 TL1230 9999", "1100", "1230", ""),
        ("BECMG AT1200 9999", "", "", "1200"),
    ],
)
def test_parse_trend_times(remarks: str, start: str, end: str, at: str) -> None:
    """Test the FM, TL, and AT time indicators."""
    (trend,) = _trend(remarks)
    for timestamp, text in ((trend.start_time, start), (trend.end_time, end), (trend.at_time, at)):
        hour, minute = int(text[:2] or 0), int(text[2:] or 0)
        assert_timestamp(timestamp, text, OBSERVED.replace(hour=hour, minute=minute))
    assert_number(trend.visibility, "9999", 9999)


@pytest.mark.parametrize(
    ("text", "observed", "expected"),
    [
        (
            "FM0030",
            datetime(2026, 12, 31, 23, 50, tzinfo=timezone.utc),
            datetime(2027, 1, 1, 0, 30, tzinfo=timezone.utc),
        ),
        (
            "FM2400",
            datetime(2026, 12, 31, 23, 50, tzinfo=timezone.utc),
            datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc),
        ),
        # A start just before the observation stays on the same day
        (
            "FM1000",
            datetime(2026, 12, 17, 10, 20, tzinfo=timezone.utc),
            datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc),
        ),
        # The day is unknown without an observation time
        ("FM1000", None, None),
    ],
)
def test_parse_trend_time_day(text: str, observed: datetime | None, expected: datetime | None) -> None:
    """Test that the day, which the TREND omits, comes from the observation time."""
    (trend,) = _trend(f"TEMPO {text} SHRA", observed)
    assert trend.start_time is not None
    assert trend.start_time.repr == text[2:]
    assert trend.start_time.dt == expected


def test_parse_with_trend() -> None:
    """Test that the trend is added without changing the observation or the remarks."""
    report = "LSZH 250550Z 04011KT 9999 FEW014 OVC016 00/M03 Q1018 TEMPO 1500 BKN014"
    data, _, _ = metar.parse("LSZH", report, date(2026, 12, 25))
    assert data is not None
    assert [trend.type for trend in data.trend] == ["TEMPO"]
    assert data.remarks == "TEMPO 1500 BKN014"
    assert_number(data.visibility, "9999", 9999)
    assert [cloud.repr for cloud in data.clouds] == ["FEW014", "OVC016"]


@pytest.mark.parametrize(
    "trend", ["BECMG", "TEMPO FM//// //// ///", "BECMG FM9 12KT 3/ BKN", "TEMPO AT1200 AT1300 $$ X"]
)
def test_parse_unreadable_trend(trend: str) -> None:
    """Test that a garbled trend does not stop or change the rest of the report."""
    report = "LSZH 250550Z 04011KT 9999 FEW014 OVC016 00/M03 Q1018"
    ref, ref_units, _ = metar.parse("LSZH", report)
    data, units, _ = metar.parse("LSZH", f"{report} {trend}")
    assert ref is not None
    assert data is not None
    assert data.trend[0].raw == trend
    assert units == ref_units
    for key in ("clouds", "flight_rules", "other", "temperature", "visibility", "wind_speed", "wx_codes"):
        assert getattr(data, key) == getattr(ref, key)


def test_trend_wind_unit_does_not_change_report_units() -> None:
    """Test that a different unit in the trend leaves the units of the report alone."""
    _, units, _ = metar.parse("LSZH", "LSZH 250550Z 04011KT 9999 00/M03 Q1018 TEMPO 04010MPS")
    assert units is not None
    assert units.wind_speed == "kt"


@pytest.mark.parametrize(("ref", "icao", "issued"), get_data(__file__, "metar"))
def test_metar_ete(ref: dict, icao: str, issued: datetime) -> None:
    """Perform an end-to-end test of all METAR JSON files."""
    station = metar.Metar(icao)
    raw = ref["data"]["raw"]
    assert station.sanitize(raw) == ref["data"]["sanitized"]
    assert station.last_updated is None
    assert station.issued is None
    assert station.sanitization is None
    assert station.parse(raw, issued=issued) is True
    assert isinstance(station.last_updated, datetime)
    assert station.issued == issued
    assert isinstance(station.sanitization, structs.Sanitization)
    assert asdict(station.data) == ref["data"]
    assert asdict(station.translations) == ref["translations"]
    assert station.summary == ref["summary"]
    assert station.speech == ref["speech"]


@pytest.mark.parametrize(
    ("report", "rules", "vis", "temp", "dew", "sanitized"),
    [
        # Zero ceiling is LIFR (issue #89)
        (
            "KJFK 010000Z AUTO 00000KT 2SM BR OVC000 04/04 A2992",
            "LIFR",
            "2",
            "04",
            "04",
            "KJFK 010000Z 00000KT 2SM BR OVC000 04/04 A2992",
        ),
        # Missing dewpoint keeps the temperature (issue #89)
        (
            "DAAT 151200Z VRB04KT CAVOK 23/// Q1026",
            "VFR",
            "CAVOK",
            "23",
            None,
            "DAAT 151200Z VRB04KT CAVOK 23/// Q1026",
        ),
        (
            "KJFK 010000Z AUTO 00000KT 10SM 04/ A2992",
            "VFR",
            "10",
            "04",
            None,
            "KJFK 010000Z 00000KT 10SM 04/ A2992",
        ),
        (
            "KJFK 010000Z AUTO 00000KT 10SM ///04 A2992",
            "VFR",
            "10",
            None,
            "04",
            "KJFK 010000Z 00000KT 10SM ///04 A2992",
        ),
        # M1/4SM and sixteenths stay visibility, not wind (issue #89)
        (
            "KFOT 151215Z AUTO 00000KT M1/4SM OVC001 06/06 A3014 RMK AO1",
            "LIFR",
            "M1/4",
            "06",
            "06",
            "KFOT 151215Z 00000KT M1/4SM OVC001 06/06 A3014 RMK AO1",
        ),
        (
            "KJFK 010000Z AUTO 00000KT M1/4SM FG 15/10 A2992",
            "LIFR",
            "M1/4",
            "15",
            "10",
            "KJFK 010000Z 00000KT M1/4SM FG 15/10 A2992",
        ),
        (
            "KJFK 010000Z AUTO 00000KT 1/16SM FG 15/10 A2992",
            "LIFR",
            "1/16",
            "15",
            "10",
            "KJFK 010000Z 00000KT 1/16SM FG 15/10 A2992",
        ),
        # Missing temperature group keeps the visibility (issue #89)
        (
            "EGLL 010000Z AUTO 00000KT 2000 ///// Q1013",
            "IFR",
            "2000",
            None,
            None,
            "EGLL 010000Z 00000KT 2000 Q1013",
        ),
    ],
)
def test_parse_keeps_values(
    report: str, rules: str, vis: str, temp: str | None, dew: str | None, sanitized: str
) -> None:
    """Test reports that used to lose a ceiling, temperature, or visibility while parsing."""
    data, _, _ = metar.parse(report[:4], report)
    assert data is not None
    assert data.flight_rules == rules
    assert data.visibility is not None
    assert data.visibility.repr == vis
    assert (data.temperature.repr if data.temperature else None) == temp
    assert (data.dewpoint.repr if data.dewpoint else None) == dew
    assert data.sanitized == sanitized


@pytest.mark.parametrize(
    ("report", "wind"),
    [
        ("KJFK 010000Z 00000KT M1/4SM FG 15/15 A2992", "00"),
        ("KJFK 010000Z AUTO 00000KT M1/4SM FG 15/15 A2992 RMK AO2", "00"),
        ("KJFK 010000Z 00000KT M1/4SM FG SKC 15/15 A2992", "00"),
        ("KJFK 010000Z 00000KT M1/4SM FG BKN250 15/15 A2992", "00"),
        ("KJFK 010000Z 18010G20KT M1/4SM +SN FZFG BKN250 M02/M03 A2992", "10"),
        ("KJFK 010000Z 18010KT M1/4SM R04R/1000FT FG SCT002 15/15 A2992", "10"),
        ("KJFK 010000Z 00000KT <1/4SM FG BKN250 15/15 A2992", "00"),
    ],
)
def test_less_than_quarter_mile_is_lifr(report: str, wind: str) -> None:
    """Test that M1/4SM has no single value but still makes a METAR LIFR.

    None of these ceilings are low enough for LIFR, so it has to come from the visibility.
    """
    data, units, _ = metar.parse(report[:4], report)
    assert data is not None
    assert units is not None
    assert units.visibility == "sm"
    assert data.visibility is not None
    assert data.visibility.repr == "M1/4"
    assert data.visibility.value is None
    assert data.flight_rules == "LIFR"
    # The visibility must not have been read as wind
    assert data.wind_speed is not None
    assert data.wind_speed.repr == wind
