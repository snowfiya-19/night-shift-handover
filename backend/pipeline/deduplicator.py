
import heapq
from datetime import timedelta

from pipeline.reader import read_kpi_rows
from pipeline.validator import (
    load_vendor_map,
    validate_and_normalize_row
)


def stream_deduplicated_rows(stats=None):
    """
    Stream validated and deduplicated KPI records.

    Rules:
    1. One record per cell per timestamp.
    2. Highest ingest_seq wins.
    3. Records may arrive up to 2 hours late.
    4. Finalized records are yielded in chronological order.
    """

    if stats is None:
        stats = {}

    stats["total_rows"] = 0
    stats["duplicate_rows"] = 0
    stats["output_rows"] = 0

    vendor_map = load_vendor_map()

    # Stores the latest winning record for each cell and timestamp.
    pending = {}

    # Keeps pending records ordered by timestamp.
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

        # Track the maximum timestamp received so far.
        if max_timestamp is None or timestamp > max_timestamp:
            max_timestamp = timestamp

        # Calculate the watermark.
        watermark = max_timestamp - allowed_lateness

        # A record older than the watermark violates the
        # maximum two-hour lateness rule.
        if timestamp < watermark:
            raise ValueError(
                f"Record arrived more than 2 hours late: "
                f"{cell_id} at {timestamp}"
            )

        key = (cell_id, timestamp)

        if key in pending:

            stats["duplicate_rows"] += 1

            # Keep the record with the highest ingest_seq.
            if ingest_seq > pending[key]["ingest_seq"]:
                pending[key] = row

        else:
            pending[key] = row

            # Add this cell/timestamp to the heap.
            heapq.heappush(
                timestamp_heap,
                (timestamp, cell_id)
            )

        # Finalize records older than the watermark.
        while timestamp_heap:

            oldest_timestamp, oldest_cell = timestamp_heap[0]

            if oldest_timestamp >= watermark:
                break

            heapq.heappop(timestamp_heap)

            oldest_key = (oldest_cell, oldest_timestamp)

            final_row = pending.pop(oldest_key)

            stats["output_rows"] += 1

            yield final_row

    # At EOF, all remaining records can be finalized.
    while timestamp_heap:

        timestamp, cell_id = heapq.heappop(timestamp_heap)

        key = (cell_id, timestamp)

        final_row = pending.pop(key)

        stats["output_rows"] += 1

        yield final_row


if __name__ == "__main__":

    statistics = {}

    print("Processing KPI records...\n")

    count = 0
    previous_timestamp = None

    for record in stream_deduplicated_rows(statistics):

        # Check chronological ordering.
        if (
            previous_timestamp is not None
            and record["ts"] < previous_timestamp
        ):
            raise ValueError("Records are not in chronological order.")

        previous_timestamp = record["ts"]
        count += 1

    print("Deduplication completed successfully.")
    print("Original rows:", statistics["total_rows"])
    print("Duplicate rows removed:", statistics["duplicate_rows"])
    print("Final unique rows:", statistics["output_rows"])
    print("Rows processed:", count)
