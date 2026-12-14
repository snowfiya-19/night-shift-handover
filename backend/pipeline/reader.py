
import csv
from pathlib import Path
from datetime import datetime


# Locate the project's data folder
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FILE = PROJECT_ROOT / "data" / "kpi_5min.csv"


def read_kpi_rows(file_path=DEFAULT_FILE):
    """
    Read the KPI CSV one row at a time.
    This avoids loading the complete dataset into memory.
    """

    required_columns = [
        "ingest_seq",
        "ts",
        "cell_id",
        "dl_bytes_total",
        "prb_util",
        "rrc_conn",
        "drop_calls",
        "call_attempts",
        "avail_sec"
    ]

    with open(file_path, mode="r", newline="", encoding="utf-8") as file:

        reader = csv.DictReader(file)

        # Check whether all required columns exist
        missing = set(required_columns) - set(reader.fieldnames or [])

        if missing:
            raise ValueError(
                f"Missing columns in KPI file: {missing}"
            )

        for row_number, row in enumerate(reader, start=2):

            try:
                # Convert timestamp into a datetime object
                row["ts"] = datetime.fromisoformat(
                    row["ts"].replace("Z", "+00:00")
                )

                # Convert numeric columns
                row["ingest_seq"] = int(row["ingest_seq"])
                row["dl_bytes_total"] = int(row["dl_bytes_total"])
                row["rrc_conn"] = float(row["rrc_conn"])
                row["drop_calls"] = int(row["drop_calls"])
                row["call_attempts"] = int(row["call_attempts"])
                row["avail_sec"] = int(row["avail_sec"])

                # Keep empty PRB values as None
                if row["prb_util"].strip() == "":
                    row["prb_util"] = None
                else:
                    row["prb_util"] = float(row["prb_util"])

                yield row

            except (ValueError, TypeError) as error:
                raise ValueError(
                    f"Invalid data at CSV row {row_number}: {error}"
                )


if __name__ == "__main__":

    count = 0

    for record in read_kpi_rows():

        if count < 5:
            print(record)

        count += 1

    print("\nTotal rows read:", count)
