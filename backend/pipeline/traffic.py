
from pipeline.deduplicator import stream_deduplicated_rows


BYTES_TO_GB = 1_000_000_000


def calculate_traffic():
    """
    Calculate traffic volume for each cell in chronological order.

    The function processes one finalized record at a time.
    """

    previous_counters = {}

    total_records = 0
    total_traffic_gb = 0.0
    restart_count = 0

    for row in stream_deduplicated_rows():

        cell_id = row["cell_id"]
        current_counter = row["dl_bytes_total"]

        if cell_id not in previous_counters:
            # First reading: traffic volume is zero.
            traffic_bytes = 0

        else:
            previous_counter = previous_counters[cell_id]

            if current_counter < previous_counter:
                # Counter reset or cell restart.
                traffic_bytes = current_counter
                restart_count += 1

            else:
                # Normal traffic calculation.
                traffic_bytes = current_counter - previous_counter

        # Save current counter for the next reading.
        previous_counters[cell_id] = current_counter

        # Convert bytes to GB.
        traffic_gb = traffic_bytes / BYTES_TO_GB

        # Add calculated values to the record.
        row["traffic_bytes"] = traffic_bytes
        row["traffic_gb"] = traffic_gb

        total_records += 1
        total_traffic_gb += traffic_gb

        yield row

    print("\nTraffic calculation completed.")
    print("Records processed:", total_records)
    print("Total traffic (GB):", round(total_traffic_gb, 4))
    print("Counter resets detected:", restart_count)


if __name__ == "__main__":

    count = 0

    for record in calculate_traffic():

        if count < 5:
            print(
                record["cell_id"],
                record["ts"],
                "Traffic:",
                round(record["traffic_gb"], 6),
                "GB"
            )

        count += 1
