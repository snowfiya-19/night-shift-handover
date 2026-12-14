
import csv
from pathlib import Path
from collections import Counter

from pipeline.reader import read_kpi_rows


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CELLS_FILE = PROJECT_ROOT / "data" / "cells.csv"


def load_vendor_map():
    """
    Read cell IDs and their vendors from cells.csv.
    """

    vendor_map = {}

    with open(CELLS_FILE, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            vendor_map[row["cell_id"]] = row["vendor"].strip().upper()

    return vendor_map


def normalize_prb(value, vendor):
    """
    Convert PRB values into percentages.

    ALPHA: Already a percentage.
    BRAVO: Already a percentage.
    CHARLIE: Ratio, so multiply by 100.
    """

    if value is None:
        return None

    if vendor == "CHARLIE":
        return round(value * 100, 4)

    if vendor in ("ALPHA", "BRAVO"):
        return value

    raise ValueError(f"Unknown vendor: {vendor}")


def validate_and_normalize_row(row, vendor_map):
    """
    Validate one KPI record and normalize its PRB value.
    """

    normalized_row = row.copy()

    cell_id = normalized_row["cell_id"]

    if cell_id not in vendor_map:
        raise ValueError(f"Cell not found in inventory: {cell_id}")

    vendor = vendor_map[cell_id]

    # Validate availability
    availability = normalized_row["avail_sec"]

    if not 0 <= availability <= 300:
        raise ValueError(
            f"Invalid availability for {cell_id}: {availability}"
        )

    # Normalize PRB
    prb = normalize_prb(
        normalized_row["prb_util"],
        vendor
    )

    # Validate normalized PRB
    if prb is not None and not 0 <= prb <= 100:
        raise ValueError(
            f"Invalid PRB value for {cell_id}: {prb}"
        )

    normalized_row["prb_util"] = prb
    normalized_row["vendor"] = vendor

    return normalized_row


def process_kpi_file():
    """
    Read, validate and normalize the KPI file
    one record at a time.
    """

    vendor_map = load_vendor_map()

    total_rows = 0
    missing_prb = 0
    vendor_counts = Counter()

    for row in read_kpi_rows():

        normalized_row = validate_and_normalize_row(
            row,
            vendor_map
        )

        total_rows += 1
        vendor_counts[normalized_row["vendor"]] += 1

        if normalized_row["prb_util"] is None:
            missing_prb += 1

    print("Validation completed successfully.")
    print("Total records:", total_rows)
    print("Missing PRB values:", missing_prb)
    print("Vendor counts:")

    for vendor, count in vendor_counts.items():
        print(f"{vendor}: {count}")


if __name__ == "__main__":
    process_kpi_file()
