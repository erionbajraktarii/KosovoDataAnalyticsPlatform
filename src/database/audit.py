"""mban rekord te secilit collector run ne tabelen audit.PipelineRun"""
from typing import Literal

from sqlalchemy import text

from src.database.connection import get_engine

# statuset perfundimtare qe lejon CK_PipelineRun_Status ("Running" e vendos vetem start_run).
# Literal: Pyright e kap nje gabim shkrimi ("Success") qe ne editor, jo vetem SQL Server ne fund te run-it.
FinalStatus = Literal["Succeeded", "Failed"]


def start_run(pipeline_name: str, source_id: str | None = None) -> int:
    """Inserto nje rresht "Running" edhe ktheja RunId."""
    with get_engine().begin() as conn:
        run_id = conn.execute(
            text(
                "INSERT INTO audit.PipelineRun (PipelineName, SourceId, StartedAtUtc, Status) "
                "OUTPUT INSERTED.RunId "
                "VALUES (:pipeline_name, :source_id, SYSUTCDATETIME(), N'Running')"
            ),
            {"pipeline_name": pipeline_name, "source_id": source_id},
        ).scalar_one()
    return run_id


def finish_run(
    run_id: int,
    status: FinalStatus,
    rows_read: int | None = None,
    output_file: str | None = None,
    error_message: str | None = None,
) -> None:
    """Ndalo nje run: vendosja kohen e perfundimit, statusin final dhe rezultatet"""
    with get_engine().begin() as conn:
        conn.execute(
            text(
                "UPDATE audit.PipelineRun "
                "SET FinishedAtUtc = SYSUTCDATETIME(), Status = :status, RowsRead = :rows_read, "
                "    OutputFile = :output_file, ErrorMessage = :error_message "
                "WHERE RunId = :run_id"
            ),
            {
                "run_id": run_id,
                "status": status,
                "rows_read": rows_read,
                "output_file": output_file,
                "error_message": error_message,
            },
        )