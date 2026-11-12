"""Shkruan tabelat Silver ne SQL (full refresh: tabela rindertohet qdo rinisje)."""
import pandas as pd

from src.database.connection import get_engine


def load_silver_table(df: pd.DataFrame, table_name: str, dtype: dict) -> None:
    """zevendso silver.<table_name> me permbajtjen e  df."""
    df.to_sql(
        table_name,
        get_engine(),
        schema="silver",
        if_exists="replace",  # drop dhe rikrijo: Silver gjith ndertohet nga Bronze
        index=False,           # mos i shkruaj numrat e rreshtav te pandas si kolon
        dtype=dtype,           # NVARCHAR per tekst ne menyre qe shkronjat shqip te ruhen mir
        chunksize=1000,        # boni send rreshtat me grupe ka 1000
    )