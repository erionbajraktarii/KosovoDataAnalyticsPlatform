"""Kontrollim te hollsishem per tabelen e popullates Silver"""
import pandas as pd

KOSOVO_TOTAL_CODE = "0"  # Kodi ASK's per rreshtin KOSOVA


def municipalities_vs_kosovo_total(df: pd.DataFrame) -> pd.DataFrame:
    """Krahaso shumen e komunave me rreshtin KOSOVA, per vit, gjini dhe grup mosha

    Bon return vetem kombinimet qe dallojn (tabela empty = e gjitha shtohet).
    Komunat e munguara(NULL) ngjehen si 0 ne shum, pra numrimi i 2011 mbulon vetem komunat qe jane numruars.
    """
    keys = ["register_id", "year", "sex_code", "age_group_code"]
    is_total = df["municipality_code_ask"] == KOSOVO_TOTAL_CODE

    kosovo = df[is_total].set_index(keys)["population"].rename("kosovo_total")
    municipalities = df[~is_total].groupby(keys)["population"].sum().rename("sum_of_municipalities")

    comparison = pd.concat([kosovo, municipalities], axis=1).reset_index()
    comparison["difference"] = comparison["kosovo_total"] - comparison["sum_of_municipalities"]
    return comparison[comparison["difference"] != 0]