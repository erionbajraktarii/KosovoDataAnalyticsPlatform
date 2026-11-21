"""listat e referencave per gjinine (config/sexes.csv) dhe grupmoshat (config/age_groups.csv)"""
import pandas as pd

from config import settings

SEX_FILE = settings.PROJECT_ROOT / "config" / "sexes.csv"
AGE_GROUP_FILE = settings.PROJECT_ROOT / "config" / "age_groups.csv"


def _read_reference(path) -> pd.DataFrame:
    # dtype=str: kodet rrine tekst; keep_default_na=False: qeliza e zbrazet rri "" (jo NaN).
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def _common_problems(df: pd.DataFrame, code_column: str) -> list[str]:
    """kontrollet qe vlejne per te dyja listat: kodet unike, flamuri is_total, emrat, renditja"""
    problems = []
    for column in [code_column, "ask_code", "sort_order"]:
        duplicates = df.loc[df[column].duplicated(), column].tolist()
        if duplicates:
            problems.append(f"duplicate {column}: {duplicates}")
    wrong = df.loc[~df["is_total"].isin(["0", "1"]), "is_total"].tolist()
    if wrong:
        problems.append(f"is_total must be 0 or 1, found {wrong}")
    if (df["is_total"] == "1").sum() != 1:
        problems.append("expected exactly one total row (is_total = 1)")
    if (df["name_sq"].str.strip() == "").any():
        problems.append("a row has no name_sq")
    if not df["sort_order"].str.isdigit().all():
        problems.append("sort_order must be a whole number")
    return problems


def load_sex_reference() -> pd.DataFrame:
    """Lexo config/sexes.csv dhe ndalo nese diqka nuk shkon"""
    df = _read_reference(SEX_FILE)
    problems = _common_problems(df, "sex_code")
    if len(df) != 3:
        problems.append(f"expected 3 rows (T, M, F), found {len(df)}")
    if problems:
        raise ValueError(f"{SEX_FILE.name} is not valid: " + "; ".join(problems))

    df["is_total"] = df["is_total"] == "1"
    df["sort_order"] = df["sort_order"].astype(int)
    return df


def _age_range_problems(df: pd.DataFrame) -> list[str]:
    """grupet (pa Gjithsej) duhet me u vazhdu pa zbraztira e pa mbivendosje: 0-4, 5-9, ..., 85+"""
    problems = []
    total = df[df["is_total"] == "1"]
    if (total["age_from"] != "").any() or (total["age_to"] != "").any():
        problems.append("the total row must have empty age_from and age_to")

    groups = df[df["is_total"] == "0"]
    if (groups["age_from"] == "").any():
        problems.append("every age group needs age_from")
        return problems
    groups = groups.assign(age_from_int=groups["age_from"].astype(int)).sort_values("age_from_int")

    expected_from = 0
    for position, row in enumerate(groups.itertuples()):
        is_last = position == len(groups) - 1
        if row.age_from_int != expected_from:
            problems.append(f"{row.age_group_code}: starts at {row.age_from_int}, expected {expected_from}")
        if row.age_to == "":
            if not is_last:
                problems.append(f"{row.age_group_code}: only the last group may be open-ended")
            continue
        age_to = int(row.age_to)
        if age_to < row.age_from_int:
            problems.append(f"{row.age_group_code}: age_to is smaller than age_from")
        expected_from = age_to + 1
    if not groups.empty and groups.iloc[-1]["age_to"] != "":
        problems.append("the last age group must be open-ended (e.g. 85+)")
    return problems


def load_age_group_reference() -> pd.DataFrame:
    """Lexo config/age_groups.csv dhe ndalo nese diqka nuk shkon"""
    df = _read_reference(AGE_GROUP_FILE)
    problems = _common_problems(df, "age_group_code") + _age_range_problems(df)
    if problems:
        raise ValueError(f"{AGE_GROUP_FILE.name} is not valid: " + "; ".join(problems))

    df["is_total"] = df["is_total"] == "1"
    df["sort_order"] = df["sort_order"].astype(int)
    # "" -> <NA> (NULL ne SQL); perndryshe numer i plote. Int64 = integer qe lejon NULL (pa float/NaN).
    for column in ["age_from", "age_to"]:
        df[column] = pd.array([int(value) if value != "" else None for value in df[column]], dtype="Int64")
    return df


def check_ask_labels(reference: pd.DataFrame, silver_pairs: pd.DataFrame) -> list[str]:
    """qdo kod ASK ne silver duhet me ardh me emrin qe presim (si te komunat).

    silver_pairs ka kolonat register_id, ask_code, ask_name. Nese ASK i rendit kodet ndryshe,
    raportojme problemin nvend qe me i qu numrat ne grupin e gabuar.
    """
    known_names = {row.ask_code: row.ask_names.split("|") for row in reference.itertuples()}

    problems = []
    for row in silver_pairs.itertuples():
        if row.ask_code not in known_names:
            problems.append(f"{row.register_id}: ASK code {row.ask_code} is not in the reference list")
        elif row.ask_name not in known_names[row.ask_code]:
            problems.append(
                f"{row.register_id}: ASK code {row.ask_code} is '{row.ask_name}', "
                f"expected one of {known_names[row.ask_code]}"
            )
    return problems
