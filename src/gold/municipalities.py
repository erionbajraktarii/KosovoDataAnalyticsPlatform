"""lista e referencave per komuna (config/municipalities.csv) dhe kontrollimet e saj"""
import pandas as pd

from config import settings

REFERENCE_FILE = settings.PROJECT_ROOT / "config" / "municipalities.csv"
EXPECTED_ROWS = 39  # Kosovo total + 38 municipalities


def load_reference() -> pd.DataFrame:
    """Lexo listen e references dhe ndalo nese eshte prishur ndonjegje"""
    # dtype=str: mbaj kodet si tekst ("01" nuk bohet 1); keep_default_na=False: "" rrin "".
    df = pd.read_csv(REFERENCE_FILE, dtype=str, keep_default_na=False, encoding="utf-8")

    problems = []
    if len(df) != EXPECTED_ROWS:
        problems.append(f"expected {EXPECTED_ROWS} rows, found {len(df)}")
    for column in ["municipality_code", "ask_code"]:
        duplicates = df.loc[df[column].duplicated(), column].tolist()
        if duplicates:
            problems.append(f"duplicate {column}: {duplicates}")
    for column in ["is_kosovo_total", "is_northern"]:
        wrong = df.loc[~df[column].isin(["0", "1"]), column].tolist()
        if wrong:
            problems.append(f"{column} must be 0 or 1, found {wrong}")
    if (df["name_sq"].str.strip() == "").any():
        problems.append("a municipality has no name")
    if problems:
        raise ValueError(f"{REFERENCE_FILE.name} is not valid: " + "; ".join(problems))

    for column in ["is_kosovo_total", "is_northern"]:
        df[column] = df[column] == "1"  # "1" -> True, "0" -> False
    return df


def check_ask_labels(reference: pd.DataFrame, silver_pairs: pd.DataFrame) -> list[str]:
    """mu siguru qe qdo kod ASK ne silver akoma vlen per komunat qe menon qe vlen

    silver_pairs ka kolonat register_id, municipality_code_ask, municipality_name_ask.
    Nese ASK e rendit listen e saj perseri, nje kod do vinte me nje emer te papritun dhe do duhej mu raportu nvend se me vendos emrat
    e njerzve ne komuna qe nuk ju perkasin.
    """
    # {"19": ["Pristina", "Prishtinë"], ...}: qdo shqiptim qe ASK perdor per at kod.
    known_names = {row.ask_code: row.ask_names.split("|") for row in reference.itertuples()}

    problems = []
    for row in silver_pairs.itertuples():
        if row.municipality_code_ask not in known_names:
            problems.append(f"{row.register_id}: ASK code {row.municipality_code_ask} is not in the reference list")
        elif row.municipality_name_ask not in known_names[row.municipality_code_ask]:
            problems.append(
                f"{row.register_id}: ASK code {row.municipality_code_ask} is '{row.municipality_name_ask}', "
                f"expected one of {known_names[row.municipality_code_ask]}"
            )
    return problems
