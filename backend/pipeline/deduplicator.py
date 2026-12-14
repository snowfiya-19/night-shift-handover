
from pathlib import Path
from pipeline.reader import read_kpi_rows
from pipeline.validator import (
    load_vendor_map,
    validate_and_normalize_row
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LATE_FILE = PROJECT_ROOT / "data" / "kpi_late.csv"


def stream_deduplicated_rows(stats=None):
    """
    Process original and late KPI files.
    Highest ingest_seq wins for each cell and timestamp.
    Output is chronological.
    """

    if stats is None:
        stats = {}

    vendor_map = load_vendor_map()

    # Read the small late file and retain its winning records.
    late_records = {}

    late_total = 0
    late_duplicates = 0

    for raw_row in read_kpi_rows(LATE_FILE):

        late_total += 1

        row = validate_and_normalize_row(
            raw_row,
            vendor_map
        )

        key = (row["cell_id"], row["ts"])

        if key in late_records:
            late_duplicates += 1

            if row["ingest_seq"] > late_records[key]["ingest_seq"]:
                late_records[key] = row
        else:
            late_records[key] = row

    # Original file is still processed row by row.
    original_stats = {}
    original_stream = iter(
        _stream_original_rows(original_stats, vendor_map)
    )

    late_stream = iter(
        sorted(
            late_records.values(),
            key=lambda row: (row["ts"], row["cell_id"])
        )
    )

    original = next(original_stream, None)
    late = next(late_stream, None)

    output_count = 0
    overlap_count = 0

    while original is not None or late is not None:

        if original is None:
            selected = late
            late = next(late_stream, None)

        elif late is None:
            selected = original
            original = next(original_stream, None)

        else:
            original_key = (original["ts"], original["cell_id"])
            late_key = (late["ts"], late["cell_id"])

            if original_key < late_key:
                selected = original
                original = next(original_stream, None)

            elif late_key < original_key:
                selected = late
                late = next(late_stream, None)

            else:
                # Same cell and timestamp: highest ingest_seq wins.
                overlap_count += 1

                selected = (
                    late
                    if late["ingest_seq"] > original["ingest_seq"]
                    else original
                )

                original = next(original_stream, None)
                late = next(late_stream, None)

        output_count += 1
        yield selected

    stats["total_rows"] = (
        original_stats["total_rows"] + late_total
    )

    stats["duplicate_rows"] = (
        original_stats["duplicate_rows"]
        + late_duplicates
        + overlap_count
    )

    stats["output_rows"] = output_count
    stats["late_rows"] = late_total
    stats["late_overlaps"] = overlap_count


def _stream_original_rows(stats, vendor_map):
    """
    Deduplicate the original feed using its two-hour watermark.
    """

    import heapq
    from datetime import timedelta

    stats["total_rows"] = 0
    stats["duplicate_rows"] = 0

    pending = {}
    timestamp_heap = []
    max_timestamp = None
    allowed_lateness = timedelta(hours=2)

    for raw_row in read_kpi_rows():

        stats["total_rows"] += 1

        row = validate_and_normalize_row(
            raw_row,
            vendor_map
        )

        timestamp = row["ts"]
        cell_id = row["cell_id"]
        ingest_seq = row["ingest_seq"]

        if max_timestamp is None or timestamp > max_timestamp:
            max_timestamp = timestamp

        watermark = max_timestamp - allowed_lateness

        if timestamp < watermark:
            raise ValueError(
                f"Original feed record arrived more than 2 hours late: "
                f"{cell_id} at {timestamp}"
            )

        key = (cell_id, timestamp)

        if key in pending:
            stats["duplicate_rows"] += 1

            if ingest_seq > pending[key]["ingest_seq"]:
                pending[key] = row

        else:
            pending[key] = row
            heapq.heappush(
                timestamp_heap,
                (timestamp, cell_id)
            )

        while timestamp_heap:

            oldest_timestamp, oldest_cell = timestamp_heap[0]

            if oldest_timestamp >= watermark:
                break

            heapq.heappop(timestamp_heap)

            oldest_key = (oldest_cell, oldest_timestamp)

            yield pending.pop(oldest_key)

    while timestamp_heap:

        timestamp, cell_id = heapq.heappop(timestamp_heap)
        key = (cell_id, timestamp)

        yield pending.pop(key)


if __name__ == "__main__":

    statistics = {}
    count = 0
    previous_timestamp = None

    print("Processing original and late KPI records...\n")

    for record in stream_deduplicated_rows(statistics):

        if (
            previous_timestamp is not None
            and record["ts"] < previous_timestamp
        ):
            raise ValueError("Records are not in chronological order.")

        previous_timestamp = record["ts"]
        count += 1

    print("Deduplication completed successfully.")
    print("Total input rows:", statistics["total_rows"])
    print("Duplicate rows removed:", statistics["duplicate_rows"])
    print("Late rows processed:", statistics["late_rows"])
    print("Late rows replacing existing readings:", statistics["late_overlaps"])
    print("Final unique readings:", statistics["output_rows"])
    print("Rows processed:", count)
