"""The two BLS CES ``time.series`` databases as ``bls.Database`` descriptors: pure data.

``ce`` is CES National (``/pub/time.series/ce/``, 13-char ids, back to 1939) and ``sm`` is CES State and Metro Area
(``/pub/time.series/sm/``, 20-char ids). Both are monthly (``M01``..``M12``) with annual averages (``M13``, on not
seasonally adjusted series only). See ``docs/ces-extraction-plan.md`` for the reasoning behind every constant here.
"""

from typing import Final, Literal, NamedTuple, Never

import polars as pl

from dd_scrape.bls import DATA_NULLABLE, DATA_SCHEMA, Database

# --------------------------------------------------------------------------------------------------------------------
# Codes shared by both databases
# --------------------------------------------------------------------------------------------------------------------

type Seasonal = Literal["S", "U"]
"""Seasonally adjusted / not seasonally adjusted: ``series_id[2]``."""
type CesPeriod = Literal["M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "M11", "M12", "M13"]
"""Calendar months plus ``M13`` (annual average, published for ``U`` series only)."""

PERIODS: Final[tuple[CesPeriod, ...]] = (
    "M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "M11", "M12", "M13",
)  # fmt: skip
_SERIES_COLUMNS_TAIL: Final = {
    "begin_year": pl.Int16,
    "begin_period": pl.String,
    "end_year": pl.Int16,
    "end_period": pl.String,
}
# Mapping files with the same layout in ``ce`` and ``sm`` (``ce.datatype`` and ``sm.data_type`` share a schema).
FOOTNOTE_SCHEMA: Final = pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String})
PERIOD_SCHEMA: Final = pl.Schema({"period": pl.String, "mm": pl.String, "month": pl.String})  # LF-only, space-padded
SEASONAL_SCHEMA: Final = pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String})
SUPERSECTOR_SCHEMA: Final = pl.Schema({"supersector_code": pl.String, "supersector_name": pl.String})
DATA_TYPE_SCHEMA: Final = pl.Schema({"data_type_code": pl.String, "data_type_text": pl.String})
_SUPERSECTOR: Final = (
    (pl.col("supersector_code") != pl.col("industry_code").str.slice(0, 2)).sum().alias("supersector <> industry[:2]")
)

# --------------------------------------------------------------------------------------------------------------------
# ce: CES National
# --------------------------------------------------------------------------------------------------------------------

type CeMapping = Literal["ce.datatype", "ce.footnote", "ce.industry", "ce.period", "ce.seasonal", "ce.supersector"]
type CeData = Literal[
    "ce.data.0.AllCESSeries",
    "ce.data.00a.TotalNonfarm.Employment",
    "ce.data.01a.CurrentSeasAE",
    "ce.data.02b.AllRealEarningsAE",
    "ce.data.03c.AllRealEarningsPE",
    "ce.data.05a.TotalPrivate.Employment",
    "ce.data.05b.TotalPrivate.AllEmployeeHoursAndEarnings",
    "ce.data.05c.TotalPrivate.ProductionEmployeeHoursAndEarnings",
    "ce.data.10a.MiningAndLogging.Employment",
    "ce.data.10b.MiningAndLogging.AllEmployeeHoursAndEarnings",
    "ce.data.10c.MiningAndLogging.ProductionEmployeeHoursAndEarnings",
    "ce.data.20a.Construction.Employment",
    "ce.data.20b.Construction.AllEmployeeHoursAndEarnings",
    "ce.data.20c.Construction.ProductionEmployeeHoursAndEarnings",
    "ce.data.30a.Manufacturing.Employment",
    "ce.data.30b.Manufacturing.AllEmployeeHoursAndEarnings",
    "ce.data.30c.Manufacturing.ProductionEmployeeHoursAndEarnings",
    "ce.data.31a.ManufacturingDurableGoods.Employment",
    "ce.data.31b.ManufacturingDurableGoods.AllEmployeeHoursAndEarnings",
    "ce.data.31c.ManufacturingDurableGoods.ProductionEmployeeHoursAndEarnings",
    "ce.data.32a.ManufacturingNondurableGoods.Employment",
    "ce.data.32b.ManufacturingNondurableGoods.AllEmployeeHoursAndEarnings",
    "ce.data.32c.ManufacturingNondurableGoods.ProductionEmployeeHoursAndEarnings",
    "ce.data.40a.TradeTransportationAndUtilities.Employment",
    "ce.data.40b.TradeTransportationAndUtilities.AllEmployeeHoursAndEarnings",
    "ce.data.40c.TradeTransportationAndUtilities.ProductionEmployeeHoursAndEarnings",
    "ce.data.41a.WholesaleTrade.Employment",
    "ce.data.41b.WholesaleTrade.AllEmployeeHoursAndEarnings",
    "ce.data.41c.WholesaleTrade.ProductionEmployeeHoursAndEarnings",
    "ce.data.42a.RetailTrade.Employment",
    "ce.data.42b.RetailTrade.AllEmployeeHoursAndEarnings",
    "ce.data.42c.RetailTrade.ProductionEmployeeHoursAndEarnings",
    "ce.data.43a.TransportationAndWarehousingAndUtilities.Employment",
    "ce.data.43b.TransportationAndWarehousingAndUtilities.AllEmployeeHoursAndEarnings",
    "ce.data.43c.TransportationAndWarehousingAndUtilities.ProductionEmployeeHoursAndEarnings",
    "ce.data.50a.Information.Employment",
    "ce.data.50b.Information.AllEmployeeHoursAndEarnings",
    "ce.data.50c.Information.ProductionEmployeeHoursAndEarnings",
    "ce.data.55a.FinancialActivities.Employment",
    "ce.data.55b.FinancialActivities.AllEmployeeHoursAndEarnings",
    "ce.data.55c.FinancialActivities.ProductionEmployeeHoursAndEarnings",
    "ce.data.60a.ProfessionalBusinessServices.Employment",
    "ce.data.60b.ProfessionalBusinessServices.AllEmployeeHoursAndEarnings",
    "ce.data.60c.ProfessionalBusinessServices.ProductionEmployeeHoursAndEarnings",
    "ce.data.65a.EducationAndHealthCare.Employment",
    "ce.data.65b.EducationAndHealthCare.AllEmployeeHoursAndEarnings",
    "ce.data.65c.EducationAndHealthCare.ProductionEmployeeHoursAndEarnings",
    "ce.data.70a.LeisureAndHospitality.Employment",
    "ce.data.70b.LeisureAndHospitality.AllEmployeeHoursAndEarnings",
    "ce.data.70c.LeisureAndHospitality.ProductionEmployeeHoursAndEarnings",
    "ce.data.80a.OtherServices.Employment",
    "ce.data.80b.OtherServices.AllEmployeeHoursAndEarnings",
    "ce.data.80c.OtherServices.ProductionEmployeeHoursAndEarnings",
    "ce.data.90a.Government.Employment",
    "ce.data.Goog",
]
"""Every data file, copied verbatim from the directory listing (the README misspells several). ``0.AllCESSeries`` is
the union of all the others: the 50 per-supersector files plus 4 rate series found only there."""
type CeTable = CeMapping | Literal["ce.series"] | CeData
type CeDoc = Literal["ce.txt", "ce.contacts"]
type CeSeriesIdField = Literal["survey", "seasonal", "industry_code", "data_type_code"]
type CeDataFootnote = Literal["A", "B", "D", "E", "F", "P"]
"""One code of a comma-separated ``footnote_codes`` (``E,F`` occurs). A data unavailable (2025 lapse in
appropriations), B/D 2025 annual average omits Oct / one month, E impacted by
the lapse, F initial release of Oct 2025 data, P preliminary."""
type CeSeriesFootnote = Literal["I"]
"""Independently seasonally adjusted."""

CE_DATA: Final[tuple[CeData, ...]] = (
    "ce.data.0.AllCESSeries",
    "ce.data.00a.TotalNonfarm.Employment",
    "ce.data.01a.CurrentSeasAE",
    "ce.data.02b.AllRealEarningsAE",
    "ce.data.03c.AllRealEarningsPE",
    "ce.data.05a.TotalPrivate.Employment",
    "ce.data.05b.TotalPrivate.AllEmployeeHoursAndEarnings",
    "ce.data.05c.TotalPrivate.ProductionEmployeeHoursAndEarnings",
    "ce.data.10a.MiningAndLogging.Employment",
    "ce.data.10b.MiningAndLogging.AllEmployeeHoursAndEarnings",
    "ce.data.10c.MiningAndLogging.ProductionEmployeeHoursAndEarnings",
    "ce.data.20a.Construction.Employment",
    "ce.data.20b.Construction.AllEmployeeHoursAndEarnings",
    "ce.data.20c.Construction.ProductionEmployeeHoursAndEarnings",
    "ce.data.30a.Manufacturing.Employment",
    "ce.data.30b.Manufacturing.AllEmployeeHoursAndEarnings",
    "ce.data.30c.Manufacturing.ProductionEmployeeHoursAndEarnings",
    "ce.data.31a.ManufacturingDurableGoods.Employment",
    "ce.data.31b.ManufacturingDurableGoods.AllEmployeeHoursAndEarnings",
    "ce.data.31c.ManufacturingDurableGoods.ProductionEmployeeHoursAndEarnings",
    "ce.data.32a.ManufacturingNondurableGoods.Employment",
    "ce.data.32b.ManufacturingNondurableGoods.AllEmployeeHoursAndEarnings",
    "ce.data.32c.ManufacturingNondurableGoods.ProductionEmployeeHoursAndEarnings",
    "ce.data.40a.TradeTransportationAndUtilities.Employment",
    "ce.data.40b.TradeTransportationAndUtilities.AllEmployeeHoursAndEarnings",
    "ce.data.40c.TradeTransportationAndUtilities.ProductionEmployeeHoursAndEarnings",
    "ce.data.41a.WholesaleTrade.Employment",
    "ce.data.41b.WholesaleTrade.AllEmployeeHoursAndEarnings",
    "ce.data.41c.WholesaleTrade.ProductionEmployeeHoursAndEarnings",
    "ce.data.42a.RetailTrade.Employment",
    "ce.data.42b.RetailTrade.AllEmployeeHoursAndEarnings",
    "ce.data.42c.RetailTrade.ProductionEmployeeHoursAndEarnings",
    "ce.data.43a.TransportationAndWarehousingAndUtilities.Employment",
    "ce.data.43b.TransportationAndWarehousingAndUtilities.AllEmployeeHoursAndEarnings",
    "ce.data.43c.TransportationAndWarehousingAndUtilities.ProductionEmployeeHoursAndEarnings",
    "ce.data.50a.Information.Employment",
    "ce.data.50b.Information.AllEmployeeHoursAndEarnings",
    "ce.data.50c.Information.ProductionEmployeeHoursAndEarnings",
    "ce.data.55a.FinancialActivities.Employment",
    "ce.data.55b.FinancialActivities.AllEmployeeHoursAndEarnings",
    "ce.data.55c.FinancialActivities.ProductionEmployeeHoursAndEarnings",
    "ce.data.60a.ProfessionalBusinessServices.Employment",
    "ce.data.60b.ProfessionalBusinessServices.AllEmployeeHoursAndEarnings",
    "ce.data.60c.ProfessionalBusinessServices.ProductionEmployeeHoursAndEarnings",
    "ce.data.65a.EducationAndHealthCare.Employment",
    "ce.data.65b.EducationAndHealthCare.AllEmployeeHoursAndEarnings",
    "ce.data.65c.EducationAndHealthCare.ProductionEmployeeHoursAndEarnings",
    "ce.data.70a.LeisureAndHospitality.Employment",
    "ce.data.70b.LeisureAndHospitality.AllEmployeeHoursAndEarnings",
    "ce.data.70c.LeisureAndHospitality.ProductionEmployeeHoursAndEarnings",
    "ce.data.80a.OtherServices.Employment",
    "ce.data.80b.OtherServices.AllEmployeeHoursAndEarnings",
    "ce.data.80c.OtherServices.ProductionEmployeeHoursAndEarnings",
    "ce.data.90a.Government.Employment",
    "ce.data.Goog",
)
CE_SERIES_ID_LAYOUT: Final[dict[CeSeriesIdField, tuple[int, int]]] = {
    "survey": (0, 2),
    "seasonal": (2, 3),
    "industry_code": (3, 11),  # the first two digits are supersector_code
    "data_type_code": (11, 13),  # digits, or C1 C2 C3 RR (collection and response rates)
}
CE_SERIES_ID_LEN: Final = 13
CE_DATA_FOOTNOTES: Final[tuple[CeDataFootnote, ...]] = ("A", "B", "D", "E", "F", "P")
CE_SERIES_FOOTNOTES: Final[tuple[CeSeriesFootnote, ...]] = ("I",)
CE_SUPPRESSED: Final[tuple[CeDataFootnote, ...]] = ("A",)
"""The only ``-`` values are 2025 M10 real earnings, all footnoted A (data unavailable)."""
CE_DOCS: Final[tuple[CeDoc, ...]] = ("ce.txt", "ce.contacts")
CE_QUARTERLY_TYPES: Final = ("19", "20", "25", "36", "37")
"""Quarterly-average datatypes: observed only at ``M03 M06 M09 M12``."""

CE_SCHEMAS: Final[dict[CeTable, pl.Schema]] = {
    "ce.datatype": DATA_TYPE_SCHEMA,
    "ce.footnote": FOOTNOTE_SCHEMA,
    "ce.industry": pl.Schema(
        {
            "industry_code": pl.String,
            "naics_code": pl.String,  # free text: 236, "part 238", "21221,3,9", and the sentinel "-" on aggregates
            "publishing_status": pl.String,
            "industry_name": pl.String,
            "display_level": pl.Int8,
            "selectable": pl.Boolean,
            "sort_sequence": pl.Int16,
        }
    ),
    "ce.period": PERIOD_SCHEMA,
    "ce.seasonal": SEASONAL_SCHEMA,
    "ce.supersector": SUPERSECTOR_SCHEMA,
    "ce.series": pl.Schema(
        {
            "series_id": pl.String,
            "supersector_code": pl.String,
            "industry_code": pl.String,
            "data_type_code": pl.String,
            "seasonal": pl.String,
            "series_title": pl.String,
            "footnote_codes": pl.String,
        }
        | _SERIES_COLUMNS_TAIL
    ),
    **dict.fromkeys(CE_DATA, DATA_SCHEMA),
}
"""Exact output schema per file; key order is fetch order (mappings, series, then the data files)."""
CE_DEFAULTS: Final[tuple[CeTable, ...]] = (
    "ce.datatype",
    "ce.footnote",
    "ce.industry",
    "ce.period",
    "ce.seasonal",
    "ce.supersector",
    "ce.series",
    "ce.data.0.AllCESSeries",
)
"""Every other ``ce.data.*`` file is a subset of ``ce.data.0.AllCESSeries``: fetch those by name only."""


class CeSeriesId(NamedTuple):
    survey: Literal["CE"]
    seasonal: Seasonal
    industry_code: str
    data_type_code: str


CE: Final[Database[CeTable, CeSeriesIdField]] = Database(
    prefix="ce",
    survey="CE",
    schemas=CE_SCHEMAS,
    defaults=CE_DEFAULTS,
    data=frozenset(CE_DATA),
    series="ce.series",
    docs=frozenset(CE_DOCS),
    nullable={"ce.series": {"footnote_codes": ""}, **dict.fromkeys(CE_DATA, DATA_NULLABLE)},
    quoted=frozenset(),
    layout=CE_SERIES_ID_LAYOUT,
    id_len=CE_SERIES_ID_LEN,
    periods=PERIODS,
    data_footnotes=CE_DATA_FOOTNOTES,
    suppressed=CE_SUPPRESSED,
    unfootnoted_gaps=(),
    series_footnotes=CE_SERIES_FOOTNOTES,
    checks={
        "ce.series": (_SUPERSECTOR,),
        **{
            name: (
                (
                    pl.col("series_id").str.slice(11, 2).is_in(CE_QUARTERLY_TYPES)
                    & ~pl.col("period").is_in(("M03", "M06", "M09", "M12"))
                )
                .sum()
                .alias(f"quarterly datatype {CE_QUARTERLY_TYPES} off M03/M06/M09/M12"),
            )
            for name in CE_DATA
        },
    },
    lookups={
        "seasonal": ("ce.seasonal", "seasonal_code", "seasonal_text"),
        "industry_code": ("ce.industry", "industry_code", "industry_name"),
        "data_type_code": ("ce.datatype", "data_type_code", "data_type_text"),
    },
)
"""CES National: 13-char ids, 22,049 series, monthly from 1939."""

# --------------------------------------------------------------------------------------------------------------------
# sm: CES State and Metro Area
# --------------------------------------------------------------------------------------------------------------------

type SmMapping = Literal[
    "sm.area", "sm.data_type", "sm.footnote", "sm.industry", "sm.period", "sm.seasonal", "sm.state", "sm.supersector"
]
type SmData = Literal[
    "sm.data.0.Current",
    "sm.data.1.Alabama",
    "sm.data.1.AllData",
    "sm.data.10a.Florida",
    "sm.data.10b.Florida",
    "sm.data.11.Georgia",
    "sm.data.12.Hawaii",
    "sm.data.13.Idaho",
    "sm.data.14.Illinois",
    "sm.data.15.Indiana",
    "sm.data.16.Iowa",
    "sm.data.17.Kansas",
    "sm.data.18.Kentucky",
    "sm.data.19.Louisiana",
    "sm.data.2.Alaska",
    "sm.data.20.Maine",
    "sm.data.21.Maryland",
    "sm.data.22.Massachusetts",
    "sm.data.23a.Michigan",
    "sm.data.23b.Michigan",
    "sm.data.24.Minnesota",
    "sm.data.25.Mississippi",
    "sm.data.26.Missouri",
    "sm.data.27.Montana",
    "sm.data.28.Nebraska",
    "sm.data.29.Nevada",
    "sm.data.3.Arizona",
    "sm.data.30.NewHampshire",
    "sm.data.31.NewJersey",
    "sm.data.32.NewMexico",
    "sm.data.33a.NewYork",
    "sm.data.33b.NewYork",
    "sm.data.34.NorthCarolina",
    "sm.data.35.NorthDakota",
    "sm.data.36.Ohio",
    "sm.data.37.Oklahoma",
    "sm.data.38.Oregon",
    "sm.data.39a.Pennsylvania",
    "sm.data.39b.Pennsylvania",
    "sm.data.4.Arkansas",
    "sm.data.40.PuertoRico",
    "sm.data.41.RhodeIsland",
    "sm.data.42.SouthCarolina",
    "sm.data.43.SouthDakota",
    "sm.data.44.Tennessee",
    "sm.data.45a.Texas",
    "sm.data.45b.Texas",
    "sm.data.45c.Texas",
    "sm.data.46.Utah",
    "sm.data.47.Vermont",
    "sm.data.48.Virginia",
    "sm.data.49.VirginIslands",
    "sm.data.50.Washington",
    "sm.data.51.WestVirginia",
    "sm.data.52.Wisconsin",
    "sm.data.53.Wyoming",
    "sm.data.54.TotalNonFarm.All",
    "sm.data.55.TotalNonFarmStateWide.All",
    "sm.data.56.TotalPrivate.Current",
    "sm.data.57.GoodsProducing.Current",
    "sm.data.58.ServiceProviding.Current",
    "sm.data.59.PrivateSevcProviding.Current",
    "sm.data.5a.California",
    "sm.data.5b.California",
    "sm.data.5c.California",
    "sm.data.6.Colorado",
    "sm.data.60.MiningAndLogging.Current",
    "sm.data.61.MiningLoggingConstr.Current",
    "sm.data.62.Construction.Current",
    "sm.data.63.Manufacturing.Current",
    "sm.data.64.DurableGoods.Current",
    "sm.data.65.NonDurableGoods.Current",
    "sm.data.66.TradeTransUtilities.Current",
    "sm.data.67.WholesaleTrade.Current",
    "sm.data.68.RetailTrade.Current",
    "sm.data.69.TransUtilities.Current",
    "sm.data.7.Connecticut",
    "sm.data.70.Information.Current",
    "sm.data.71.FinancialActivities.Current",
    "sm.data.72.ProfBusSrvc.Current",
    "sm.data.73.EduHealthSrvc.Current",
    "sm.data.74.LeisureAndHospitality.Current",
    "sm.data.75.OtherServices.Current",
    "sm.data.76.Government.Current",
    "sm.data.8.Delaware",
    "sm.data.9.DC",
]
"""Every data file, copied verbatim from the directory listing. ``1.AllData`` is the union of the 61 per-state files
plus the 8 state 00/99 diffusion series; ``0.Current`` is AllData from 2006 on, ``54``..``76`` are supersector cuts.
The number in a state file name is an index, not the FIPS code (``40.PuertoRico`` is state ``72``)."""
type SmTable = SmMapping | Literal["sm.series"] | SmData
type SmDoc = Literal["sm.txt", "sm.contacts"]
type SmSeriesIdField = Literal["survey", "seasonal", "state_code", "area_code", "industry_code", "data_type_code"]
type SmDataFootnote = Literal["C", "P"]
"""C correction, P preliminary. Neither explains a missing value: sm has never published a ``-``."""
type SmSeriesFootnote = Never
"""``sm.series.footnote_codes`` is empty on every row: no code is valid there."""

SM_DATA: Final[tuple[SmData, ...]] = (
    "sm.data.0.Current",
    "sm.data.1.Alabama",
    "sm.data.1.AllData",
    "sm.data.10a.Florida",
    "sm.data.10b.Florida",
    "sm.data.11.Georgia",
    "sm.data.12.Hawaii",
    "sm.data.13.Idaho",
    "sm.data.14.Illinois",
    "sm.data.15.Indiana",
    "sm.data.16.Iowa",
    "sm.data.17.Kansas",
    "sm.data.18.Kentucky",
    "sm.data.19.Louisiana",
    "sm.data.2.Alaska",
    "sm.data.20.Maine",
    "sm.data.21.Maryland",
    "sm.data.22.Massachusetts",
    "sm.data.23a.Michigan",
    "sm.data.23b.Michigan",
    "sm.data.24.Minnesota",
    "sm.data.25.Mississippi",
    "sm.data.26.Missouri",
    "sm.data.27.Montana",
    "sm.data.28.Nebraska",
    "sm.data.29.Nevada",
    "sm.data.3.Arizona",
    "sm.data.30.NewHampshire",
    "sm.data.31.NewJersey",
    "sm.data.32.NewMexico",
    "sm.data.33a.NewYork",
    "sm.data.33b.NewYork",
    "sm.data.34.NorthCarolina",
    "sm.data.35.NorthDakota",
    "sm.data.36.Ohio",
    "sm.data.37.Oklahoma",
    "sm.data.38.Oregon",
    "sm.data.39a.Pennsylvania",
    "sm.data.39b.Pennsylvania",
    "sm.data.4.Arkansas",
    "sm.data.40.PuertoRico",
    "sm.data.41.RhodeIsland",
    "sm.data.42.SouthCarolina",
    "sm.data.43.SouthDakota",
    "sm.data.44.Tennessee",
    "sm.data.45a.Texas",
    "sm.data.45b.Texas",
    "sm.data.45c.Texas",
    "sm.data.46.Utah",
    "sm.data.47.Vermont",
    "sm.data.48.Virginia",
    "sm.data.49.VirginIslands",
    "sm.data.50.Washington",
    "sm.data.51.WestVirginia",
    "sm.data.52.Wisconsin",
    "sm.data.53.Wyoming",
    "sm.data.54.TotalNonFarm.All",
    "sm.data.55.TotalNonFarmStateWide.All",
    "sm.data.56.TotalPrivate.Current",
    "sm.data.57.GoodsProducing.Current",
    "sm.data.58.ServiceProviding.Current",
    "sm.data.59.PrivateSevcProviding.Current",
    "sm.data.5a.California",
    "sm.data.5b.California",
    "sm.data.5c.California",
    "sm.data.6.Colorado",
    "sm.data.60.MiningAndLogging.Current",
    "sm.data.61.MiningLoggingConstr.Current",
    "sm.data.62.Construction.Current",
    "sm.data.63.Manufacturing.Current",
    "sm.data.64.DurableGoods.Current",
    "sm.data.65.NonDurableGoods.Current",
    "sm.data.66.TradeTransUtilities.Current",
    "sm.data.67.WholesaleTrade.Current",
    "sm.data.68.RetailTrade.Current",
    "sm.data.69.TransUtilities.Current",
    "sm.data.7.Connecticut",
    "sm.data.70.Information.Current",
    "sm.data.71.FinancialActivities.Current",
    "sm.data.72.ProfBusSrvc.Current",
    "sm.data.73.EduHealthSrvc.Current",
    "sm.data.74.LeisureAndHospitality.Current",
    "sm.data.75.OtherServices.Current",
    "sm.data.76.Government.Current",
    "sm.data.8.Delaware",
    "sm.data.9.DC",
)
SM_SERIES_ID_LAYOUT: Final[dict[SmSeriesIdField, tuple[int, int]]] = {
    "survey": (0, 2),
    "seasonal": (2, 3),
    "state_code": (3, 5),
    "area_code": (5, 10),  # 00000 = statewide
    "industry_code": (10, 18),  # the first two digits are supersector_code
    "data_type_code": (18, 20),
}
SM_SERIES_ID_LEN: Final = 20
SM_DATA_FOOTNOTES: Final[tuple[SmDataFootnote, ...]] = ("C", "P")
SM_SUPPRESSED: Final[tuple[SmDataFootnote, ...]] = ()
"""No footnote explains a ``-``: one passes only on a series in ``SM_UNFOOTNOTED_GAPS``, any other fails loudly."""
SM_UNFOOTNOTED_GAPS: Final[tuple[str, ...]] = ("SMU53451040000000001",)
"""Tacoma-Lakewood, WA total nonfarm (NSA) is ``-`` with no footnote for all 65 periods of 1982-1986 (vintage
2026-10-20). It is the only unfootnoted ``-`` in ``sm.data.1.AllData``."""
SM_SERIES_FOOTNOTES: Final[tuple[SmSeriesFootnote, ...]] = ()
SM_DOCS: Final[tuple[SmDoc, ...]] = ("sm.txt", "sm.contacts")

SM_SCHEMAS: Final[dict[SmTable, pl.Schema]] = {
    "sm.area": pl.Schema({"area_code": pl.String, "area_name": pl.String}),
    "sm.data_type": DATA_TYPE_SCHEMA,
    "sm.footnote": FOOTNOTE_SCHEMA,
    "sm.industry": pl.Schema({"industry_code": pl.String, "industry_name": pl.String}),
    "sm.period": PERIOD_SCHEMA,
    "sm.seasonal": SEASONAL_SCHEMA,
    "sm.state": pl.Schema({"state_code": pl.String, "state_name": pl.String}),
    "sm.supersector": SUPERSECTOR_SCHEMA,
    "sm.series": pl.Schema(
        {
            "series_id": pl.String,
            "state_code": pl.String,
            "area_code": pl.String,
            "supersector_code": pl.String,
            "industry_code": pl.String,
            "data_type_code": pl.String,
            "seasonal": pl.String,
            "benchmark_year": pl.Int16,
            "footnote_codes": pl.String,
        }
        | _SERIES_COLUMNS_TAIL
    ),
    **dict.fromkeys(SM_DATA, DATA_SCHEMA),
}
"""Exact output schema per file; key order is fetch order (mappings, series, then the data files)."""
SM_DEFAULTS: Final[tuple[SmTable, ...]] = (
    "sm.area",
    "sm.data_type",
    "sm.footnote",
    "sm.industry",
    "sm.period",
    "sm.seasonal",
    "sm.state",
    "sm.supersector",
    "sm.series",
    "sm.data.1.AllData",
)
"""Every other ``sm.data.*`` file is a subset of ``sm.data.1.AllData``: fetch those by name only."""


class SmSeriesId(NamedTuple):
    survey: Literal["SM"]
    seasonal: Seasonal
    state_code: str
    area_code: str
    industry_code: str
    data_type_code: str


SM: Final[Database[SmTable, SmSeriesIdField]] = Database(
    prefix="sm",
    survey="SM",
    schemas=SM_SCHEMAS,
    defaults=SM_DEFAULTS,
    data=frozenset(SM_DATA),
    series="sm.series",
    docs=frozenset(SM_DOCS),
    nullable={"sm.series": {"footnote_codes": ""}, **dict.fromkeys(SM_DATA, DATA_NULLABLE)},
    quoted=frozenset(),
    layout=SM_SERIES_ID_LAYOUT,
    id_len=SM_SERIES_ID_LEN,
    periods=PERIODS,
    data_footnotes=SM_DATA_FOOTNOTES,
    suppressed=SM_SUPPRESSED,
    unfootnoted_gaps=SM_UNFOOTNOTED_GAPS,
    series_footnotes=SM_SERIES_FOOTNOTES,
    checks={"sm.series": (_SUPERSECTOR,)},
    lookups={
        "seasonal": ("sm.seasonal", "seasonal_code", "seasonal_text"),
        "state_code": ("sm.state", "state_code", "state_name"),
        "area_code": ("sm.area", "area_code", "area_name"),
        "industry_code": ("sm.industry", "industry_code", "industry_name"),
        "data_type_code": ("sm.data_type", "data_type_code", "data_type_text"),
    },
)
"""CES State and Metro Area: 20-char ids, 22,927 series, mostly from 1990."""


def parse_series_id(series_id: str) -> CeSeriesId | SmSeriesId:
    """Decompose a CES ``series_id`` (13-char ``CE`` or 20-char ``SM``, surrounding padding tolerated)."""
    s: str = series_id.strip()
    ce: dict[CeSeriesIdField, str] = {f: s[start:stop] for f, (start, stop) in CE_SERIES_ID_LAYOUT.items()}
    sm: dict[SmSeriesIdField, str] = {f: s[start:stop] for f, (start, stop) in SM_SERIES_ID_LAYOUT.items()}
    match len(s), s[:2], s[2:3], s.isascii() and s.isalnum():
        case (13, "CE", ("S" | "U") as seasonal, True):
            return CeSeriesId("CE", seasonal, ce["industry_code"], ce["data_type_code"])
        case (20, "SM", ("S" | "U") as seasonal, True):
            return SmSeriesId(
                "SM", seasonal, sm["state_code"], sm["area_code"], sm["industry_code"], sm["data_type_code"]
            )
    raise ValueError(
        f"not a CES series_id (CE + S/U + 10 codes = {CE_SERIES_ID_LEN} chars, "
        f"or SM + S/U + 17 codes = {SM_SERIES_ID_LEN} chars): {series_id!r}"
    )
