
from pathlib import Path
from datetime import datetime, timedelta, timezone
import csv

from pipeline.traffic import calculate_traffic


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CELLS_FILE = PROJECT_ROOT / "data" / "cells.csv"

DAY_1 = datetime(2026, 12, 7, tzinfo=timezone.utc).date()
DAY_2 = datetime(2026, 12, 8, tzinfo=timezone.utc).date()

INTERVAL = timedelta(minutes=5)

BASELINE_THRESHOLD_BYTES = 1_000_000
MIN_ZERO_INTERVALS = 3


def load_cell_sites():
    """Load cell-to-site mapping from cells.csv."""

    cell_sites = {}

    with open(CELLS_FILE, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            cell_sites[row["cell_id"]] = row["site_id"]

    return cell_sites


def get_slot(timestamp):
    """Get the five-minute slot within a day."""

    return timestamp.hour * 12 + timestamp.minute // 5


def detect_sleeping_cells():
    """
    Compare Day 2 traffic against reliable Day 1 baseline intervals.

    A Day 1 baseline is accepted only when consecutive readings
    are exactly five minutes apart.
    """

    cell_sites = load_cell_sites()

    baseline = {}
    previous_timestamps = {}

    active_runs = {}
    suspects = []

    def finish_run(cell_id):
        """Save a qualifying zero-traffic run."""

        run = active_runs.pop(cell_id, None)

        if run is None:
            return

        if len(run["expected_bytes"]) < MIN_ZERO_INTERVALS:
            return

        expected_total = sum(run["expected_bytes"])
        interval_count = len(run["expected_bytes"])

        suspects.append({
            "cell_id": cell_id,
            "site_id": cell_sites[cell_id],
            "start": run["start"],
            "end": run["last_timestamp"] + INTERVAL,
            "consecutive_zero_intervals": interval_count,
            "expected_day1_gb": round(
                expected_total / 1_000_000_000, 6
            ),
            "average_expected_day1_mb": round(
                expected_total / interval_count / 1_000_000, 2
            ),
            "actual_day2_gb": 0.0,
            "minimum_availability_sec": min(run["availability"]),
            "reason": (
                "Cell was available but had zero traffic for "
                "consecutive intervals despite meaningful Day 1 traffic."
            )
        })

    for row in calculate_traffic():

        cell_id = row["cell_id"]
        timestamp = row["ts"]
        day = timestamp.date()

        traffic_bytes = row["traffic_bytes"]
        availability = row["avail_sec"]

        previous_timestamp = previous_timestamps.get(cell_id)

        consecutive_reading = (
            previous_timestamp is not None
            and timestamp - previous_timestamp == INTERVAL
        )

        previous_timestamps[cell_id] = timestamp

        # Build Day 1 baseline using only consecutive readings.
        if day == DAY_1:

            if (
                consecutive_reading
                and availability > 0
                and traffic_bytes >= BASELINE_THRESHOLD_BYTES
            ):
                baseline[(cell_id, get_slot(timestamp))] = traffic_bytes

            continue

        if day != DAY_2:
            continue

        slot = get_slot(timestamp)
        expected_bytes = baseline.get((cell_id, slot))

        is_suspect_interval = (
            consecutive_reading
            and availability > 0
            and traffic_bytes == 0
            and expected_bytes is not None
        )

        current_run = active_runs.get(cell_id)

        if is_suspect_interval:

            if (
                current_run is not None
                and timestamp - current_run["last_timestamp"] != INTERVAL
            ):
                finish_run(cell_id)
                current_run = None

            if current_run is None:
                active_runs[cell_id] = {
                    "start": timestamp,
                    "last_timestamp": timestamp,
                    "expected_bytes": [expected_bytes],
                    "availability": [availability]
                }

            else:
                current_run["last_timestamp"] = timestamp
                current_run["expected_bytes"].append(expected_bytes)
                current_run["availability"].append(availability)

        else:
            if current_run is not None:
                finish_run(cell_id)

    # Finish runs remaining at the end of the dataset.
    for cell_id in list(active_runs.keys()):
        finish_run(cell_id)

    return suspects


if __name__ == "__main__":

    results = detect_sleeping_cells()

    print("\nSleeping-cell detection completed.")
    print("Sleeping-cell suspects:", len(results))

    print("\nFirst 10 suspects:")

    for suspect in results[:10]:
        print(suspect)
