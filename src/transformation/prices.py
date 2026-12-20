"""ASK IHCK (ECO-01) nga bronze ne silver: nje rresht per muaj dhe tregues.

KUJDES: ASK e kaloi indeksin ne bazen 2025=100 qe nga 2026M04, por etiketa dhe titulli ende thone
"2015 = 100". Nje seri e vetme do te binte nga 142.6 ne 106.6 pa asnje arsye ekonomike.
Prandaj indeksi ndahet ne dy tregues (HICP_INDEX_2015 / HICP_INDEX_2025) dhe thyerja verifikohet
me ndryshimet mujore te vete ASK-se: nese thyerja levize ose shfaqet nje tjeter, ngarkimi ndalet.
"""
import pandas as pd
from sqlalchemy.types import Boolean, DateTime, Float, Integer, NVARCHAR

from config.sources import ASK_INDICATORS
from src.transformation.common import map_ask_codes, parse_number, pxweb_to_dataframe, to_naive_utc

MISSING_MARKERS = {".", ":"}  # ":" = para fillimit te serise (2002), "." = indeksi pa publikuar (nga 2026M07)

HICP_REBASE_MONTH = "2026M04"  # muaji i pare ne bazen e re (2025 = 100)
HICP_NEW_BASE_YEAR = 2025
REBASE_GAP_PP = 10.0           # ndryshimi i llogaritur vs ai i ASK: me shume se kaq = thyerje bazes (2026M04: 26 pp)
WARN_GAP_PP = 0.5              # mes 0.5 dhe 10 pp = mosperputhje ne te dhenat e ASK (p.sh. 2025M04: 2.0% vs 0.2%)
MAX_REBASE_GAP = 0.3           # indeksi i ri vs indeksi i vjeter i rillogaritur ne bazen 2025

SILVER_DTYPES = {
    "register_id": NVARCHAR(20),
    "period_code_ask": NVARCHAR(10),   # p.sh. 2026M04
    "year": Integer(),
    "month": Integer(),
    "indicator_code": NVARCHAR(30),
    "measure_label_ask": NVARCHAR(200),
    "value": Float(),
    "is_missing": Boolean(),
    "source_file": NVARCHAR(400),
    "downloaded_at_utc": DateTime(),
}


def check_hicp_rebase(index: pd.Series, mom_pct: pd.Series) -> list[str]:
    """Krahaso ndryshimin e llogaritur te indeksit me ndryshimin mujor te ASK.

    index, mom_pct: seri me periudhen e normalizuar (p.sh. '2025M12') si indeks, te renditura sipas kohes.
    Ndalon nese thyerja e bazes nuk eshte sakt ne HICP_REBASE_MONTH. Kthen mosperputhjet e vogla
    (WARN_GAP_PP - REBASE_GAP_PP) si tekst, qe pipeline-i t'i shkruaj si paralajmerim - numrat e ASK mbeten.
    """
    implied = (index / index.shift(1) - 1) * 100
    gap = (implied - mom_pct).abs()
    breaks = sorted(gap[gap > REBASE_GAP_PP].index)
    warnings = [
        f"{period}: index change {implied[period]:.2f}% but ASK monthly change {mom_pct[period]}%"
        for period in sorted(gap[(gap > WARN_GAP_PP) & (gap <= REBASE_GAP_PP)].index)
    ]
    if breaks != [HICP_REBASE_MONTH]:
        raise ValueError(f"ECO-01: expected one index base change at {HICP_REBASE_MONTH}, found {breaks}")

    # verifiko bazen e re: indeksi i vjeter i muajit para thyerjes, i shtyre me ndryshimin mujor te ASK
    # dhe i ndare me mesataren e vitit baze, duhet me dhene indeksin e ri te publikuar
    position = list(index.index).index(HICP_REBASE_MONTH)
    previous = index.iloc[position - 1]
    base_year = index[[p.startswith(str(HICP_NEW_BASE_YEAR)) for p in index.index]]
    if len(base_year) != 12 or base_year.isna().any():
        raise ValueError(f"ECO-01: need 12 index values for {HICP_NEW_BASE_YEAR} to verify the new base")
    expected_new = previous * (1 + mom_pct[HICP_REBASE_MONTH] / 100) / base_year.mean() * 100
    if abs(expected_new - index[HICP_REBASE_MONTH]) > MAX_REBASE_GAP:
        raise ValueError(
            f"ECO-01: index {index[HICP_REBASE_MONTH]} at {HICP_REBASE_MONTH} is not on base "
            f"{HICP_NEW_BASE_YEAR}=100 (expected about {expected_new:.1f})"
        )
    return warnings


def transform_eco01(bronze: dict, source_file: str) -> tuple[pd.DataFrame, list[str]]:
    """ECO-01: indeksi, ndryshimi mujor dhe vjetor ne perqindje, sipas muajit.

    Kthen (rreshtat Silver, paralajmerimet per mosperputhje ne te dhenat e ASK).
    """
    df = pxweb_to_dataframe(bronze)
    df = df[["Viti/muaji_code", "variabla_code", "variabla_label", "value_text"]].copy()  # KeyError nese riemertohen

    df["indicator_code"] = map_ask_codes(
        bronze["register_id"], df["variabla_code"], df["variabla_label"], ASK_INDICATORS["ECO-01"]
    )
    df["value"] = pd.to_numeric(df["value_text"].map(lambda text: parse_number(text, MISSING_MARKERS)))
    df["period_code_ask"] = df["Viti/muaji_code"]  # ruhet si e dergoi ASK
    # ASK e shkruan janarin 2007 si "2007M1" (pa zero). Pranojme 1-2 shifra dhe krijojme kod te normalizuar
    # "2007M01": vetem ai renditet sakt si tekst ("2007M1" do dilte pas "2007M09").
    parts = df["period_code_ask"].str.extract(r"^(\d{4})M(\d{1,2})$")
    if parts.isna().any().any():
        raise ValueError(f"ECO-01: unexpected period codes {sorted(set(df.loc[parts[0].isna(), 'period_code_ask']))}")
    df["year"] = parts[0].astype(int)
    df["month"] = parts[1].astype(int)
    if not df["month"].between(1, 12).all():
        raise ValueError("ECO-01: month outside 1-12")
    period = df["year"].astype(str) + "M" + df["month"].map("{:02d}".format)
    if df.assign(period=period).duplicated(["period", "indicator_code"]).any():
        raise ValueError("ECO-01: the same month appears twice after normalising the period codes")

    wide = df.assign(period=period).pivot(index="period", columns="indicator_code", values="value").sort_index()
    warnings = check_hicp_rebase(wide["HICP_INDEX"], wide["HICP_MOM_PCT"])

    is_index = df["indicator_code"] == "HICP_INDEX"
    new_base = period >= HICP_REBASE_MONTH  # kodet e normalizuara renditen kronologjikisht si tekst
    df.loc[is_index & ~new_base, "indicator_code"] = "HICP_INDEX_2015"
    df.loc[is_index & new_base, "indicator_code"] = "HICP_INDEX_2025"

    df["measure_label_ask"] = df["variabla_label"].str.strip()
    df["is_missing"] = df["value"].isna()
    df["register_id"] = bronze["register_id"]
    df["source_file"] = source_file
    df["downloaded_at_utc"] = to_naive_utc(bronze["downloaded_at_utc"])
    silver = df[list(SILVER_DTYPES)].sort_values(["indicator_code", "year", "month"]).reset_index(drop=True)
    return silver, warnings
