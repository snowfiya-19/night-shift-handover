
import csv
from pathlib import Path
from datetime import timedelta
from zoneinfo import ZoneInfo

from pipeline.deduplicator import stream_deduplicated_rows


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CELLS_FILE = PROJECT_ROOT / "data" / "cells.csv"
MAINTENANCE_FILE = PROJECT_ROOT / "data" / "maintenance.csv"

INTERVAL = timedelta(minutes=5)
IST = ZoneInfo("Asia/Kolkata")


def load_cell_sites():
    """Load cell-to-site mapping from cells.csv."""

    cell_sites = {}

    with open(CELLS_FILE, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            cell_sites[row["cell_id"]] = row["site_id"]

    return cell_sites


def load_maintenance_windows():
    """Load maintenance windows and convert them to timezone-aware IST."""

    windows = {}

    with open(MAINTENANCE_FILE, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            site_id = row["site_id"]

            start = __import__("datetime").datetime.strptime(
                row["start_ist"], "%Y-%m-%d %H:%M"
            ).replace(tzinfo=IST)

            end = __import__("datetime").datetime.strptime(
                row["end_ist"], "%Y-%m-%d %H:%M"
            ).replace(tzinfo=IST)

            windows.setdefault(site_id, []).append({
                "ticket": row["ticket"],
                "start": start,
                "end": end
            })

    return windows


def find_cell_incidents():
    """
    Find runs of at least three consecutive down intervals.

    A missing interval or an available reading breaks the run.
    """

    cell_sites = load_cell_sites()

    # Current downtime run for each cell.
    active_runs = {}

    # Completed cell-level incidents.
    incidents = []

    for row in stream_deduplicated_rows():

        cell_id = row["cell_id"]
        timestamp = row["ts"]

        is_down = row["avail_sec"] == 0

        current_run = active_runs.get(cell_id)

        if is_down:

            if current_run is None:
                active_runs[cell_id] = {
                    "cell_id": cell_id,
                    "site_id": cell_sites[cell_id],
                    "start": timestamp,
                    "last_timestamp": timestamp,
                    "interval_count": 1
                }

            elif timestamp - current_run["last_timestamp"] == INTERVAL:

                current_run["last_timestamp"] = timestamp
                current_run["interval_count"] += 1

            else:
                # A time gap means the previous run is not consecutive.
                finish_run(current_run, incidents)

                active_runs[cell_id] = {
                    "cell_id": cell_id,
                    "site_id": cell_sites[cell_id],
                    "start": timestamp,
                    "last_timestamp": timestamp,
                    "interval_count": 1
                }

        else:
            # An available reading ends the downtime run.
            if current_run is not None:
                finish_run(current_run, incidents)
                del active_runs[cell_id]

    # Finish runs that continue until the end of the file.
    for run in active_runs.values():
        finish_run(run, incidents)

    return incidents


def finish_run(run, incidents):
    """Save a downtime run only when it has at least three intervals."""

    if run["interval_count"] >= 3:

        incidents.append({
            "cell_id": run["cell_id"],
            "site_id": run["site_id"],
            "start": run["start"],
            "end": run["last_timestamp"] + INTERVAL,
            "interval_count": run["interval_count"]
        })


def merge_site_incidents(incidents):
    """
    Merge overlapping incidents belonging to the same site.
    """

    incidents.sort(
        key=lambda item: (item["site_id"], item["start"])
    )

    merged = []

    for incident in incidents:

        if not merged:
            merged.append({
                **incident,
                "cell_ids": [incident["cell_id"]]
            })
            continue

        previous = merged[-1]

        if (
            incident["site_id"] == previous["site_id"]
            and incident["start"] <= previous["end"]
        ):
            previous["end"] = max(
                previous["end"],
                incident["end"]
            )

            previous["cell_ids"].append(incident["cell_id"])

            previous["interval_count"] = max(
                previous["interval_count"],
                incident["interval_count"]
            )

        else:
            merged.append({
                **incident,
                "cell_ids": [incident["cell_id"]]
            })

    return merged


def classify_incidents(incidents):
    """Classify each site incident as planned or unplanned."""

    maintenance_windows = load_maintenance_windows()

    for incident in incidents:

        site_id = incident["site_id"]

        # Convert UTC incident times to IST.
        start_ist = incident["start"].astimezone(IST)
        end_ist = incident["end"].astimezone(IST)

        incident["start_ist"] = start_ist
        incident["end_ist"] = end_ist

        incident["status"] = "unplanned"
        incident["maintenance_ticket"] = None

        for window in maintenance_windows.get(site_id, []):

            # The entire incident must fall inside the window.
            if (
                start_ist >= window["start"]
                and end_ist <= window["end"]
            ):
                incident["status"] = "planned"
                incident["maintenance_ticket"] = window["ticket"]
                break

    return incidents


def detect_incidents():
    """Run the complete incident detection process."""

    cell_incidents = find_cell_incidents()

    site_incidents = merge_site_incidents(cell_incidents)

    final_incidents = classify_incidents(site_incidents)

    return final_incidents


if __name__ == "__main__":

    results = detect_incidents()

    planned = sum(
        1 for incident in results
        if incident["status"] == "planned"
    )

    unplanned = sum(
        1 for incident in results
        if incident["status"] == "unplanned"
    )

    print("\nIncident detection completed.")
    print("Total site incidents:", len(results))
    print("Planned incidents:", planned)
    print("Unplanned incidents:", unplanned)

    print("\nFirst 10 incidents:")

    for incident in results[:10]:

        print({
            "site_id": incident["site_id"],
            "cell_ids": incident["cell_ids"],
            "start_ist": incident["start_ist"].isoformat(),
            "end_ist": incident["end_ist"].isoformat(),
            "status": incident["status"],
            "maintenance_ticket": incident["maintenance_ticket"]
        })
