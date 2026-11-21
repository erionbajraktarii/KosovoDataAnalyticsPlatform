"""periudhat per gold.DimPeriod: vitet, tremujoret dhe muajt, te gjeneruara nga kalendari.

Nuk ka CSV: kalendari eshte logjike, jo liste qe mirembahet me dore. Per me zgjeru intervalin
ndrysho FIRST_YEAR / LAST_YEAR - MERGE i shton rreshtat e ri, qelsat ekzistues nuk ndryshojn.
"""
import calendar
from datetime import date

import pandas as pd

FIRST_YEAR = 2000  # World Bank fillon ne 2000; censusi 2011, HICP 2002M05
LAST_YEAR = 2030   # hapesire per publikimet e ardhshme

# PeriodType: vlera qe kodi dhe CHECK constraint i krahasojn - KURR mos i perkthe.
YEAR, QUARTER, MONTH = "Year", "Quarter", "Month"
TYPE_RANK = {YEAR: 1, QUARTER: 2, MONTH: 3}  # brenda te njejtes date fillimi: viti, tremujori, muaji

MONTH_NAMES_SQ = [
    "Janar", "Shkurt", "Mars", "Prill", "Maj", "Qershor",
    "Korrik", "Gusht", "Shtator", "Tetor", "Nëntor", "Dhjetor",
]


def _row(code, period_type, name_sq, year, quarter, month, start, end) -> dict:
    return {
        "period_code": code,
        "period_type": period_type,
        "name_sq": name_sq,
        "year": year,
        "quarter": quarter,
        "month": month,
        "start_date": start,
        "end_date": end,
        # p.sh. 2024 -> 20240101, 2024 T2 -> 20240402, Prill 2024 -> 20240403: kronologjik dhe unik
        "sort_order": start.year * 10000 + start.month * 100 + TYPE_RANK[period_type],
    }


def build_periods(first_year: int = FIRST_YEAR, last_year: int = LAST_YEAR) -> pd.DataFrame:
    """nje rresht per qdo vit, tremujor dhe muaj nga first_year deri last_year (perfshire)"""
    rows = []
    for year in range(first_year, last_year + 1):
        rows.append(_row(f"{year}", YEAR, f"{year}", year, None, None,
                         date(year, 1, 1), date(year, 12, 31)))
        for quarter in range(1, 5):
            first_month = 3 * quarter - 2  # T1 -> 1, T2 -> 4, T3 -> 7, T4 -> 10
            last_month = first_month + 2
            last_day = calendar.monthrange(year, last_month)[1]  # 28-31, viti i brishte llogaritet vete
            rows.append(_row(f"{year}-Q{quarter}", QUARTER, f"{year} T{quarter}", year, quarter, None,
                             date(year, first_month, 1), date(year, last_month, last_day)))
        for month in range(1, 13):
            quarter = (month - 1) // 3 + 1
            last_day = calendar.monthrange(year, month)[1]
            rows.append(_row(f"{year}-M{month:02d}", MONTH, f"{MONTH_NAMES_SQ[month - 1]} {year}",
                             year, quarter, month, date(year, month, 1), date(year, month, last_day)))

    df = pd.DataFrame(rows)
    for column in ["quarter", "month"]:
        df[column] = df[column].astype("Int64")  # integer qe lejon NULL (jo float/NaN)
    check_periods(df, first_year, last_year)
    return df


def check_periods(df: pd.DataFrame, first_year: int, last_year: int) -> None:
    """ndalo nese kalendari i gjeneruar ka gabime (nuk duhet me ndodh, po e verifikojme)"""
    problems = []
    years = last_year - first_year + 1
    expected = {YEAR: years, QUARTER: 4 * years, MONTH: 12 * years}
    counts = df["period_type"].value_counts().to_dict()
    if counts != expected:
        problems.append(f"expected {expected} rows per type, found {counts}")
    for column in ["period_code", "sort_order", "name_sq"]:
        duplicates = df.loc[df[column].duplicated(), column].tolist()
        if duplicates:
            problems.append(f"duplicate {column}: {duplicates[:5]}")

    # tremujoret dhe muajt e qdo viti duhet me e mbulu vitin dite per dite, pa zbraztira
    for period_type in [QUARTER, MONTH]:
        part = df[df["period_type"] == period_type].sort_values("start_date")
        for year, group in part.groupby("year"):
            starts, ends = list(group["start_date"]), list(group["end_date"])
            gaps = [s for s, e in zip(starts[1:], ends[:-1]) if (s - e).days != 1]
            if starts[0] != date(year, 1, 1) or ends[-1] != date(year, 12, 31) or gaps:
                problems.append(f"{period_type} periods don't cover {year} exactly")
    if problems:
        raise ValueError("DimPeriod is not valid: " + "; ".join(problems))


def check_years_covered(periods: pd.DataFrame, silver_years: pd.DataFrame) -> list[str]:
    """qdo vit ne Silver duhet me ekzistu ne DimPeriod; perndryshe faktet s'kane ku me u lidh.

    silver_years ka kolonat source (emri i tabeles silver) dhe year.
    """
    known = set(periods.loc[periods["period_type"] == YEAR, "year"])
    return [
        f"{row.source}: year {row.year} is outside DimPeriod ({min(known)}-{max(known)})"
        for row in silver_years.itertuples()
        if row.year not in known
    ]
