
import multiprocessing
import hashlib

from pipeline.deduplicator import stream_deduplicated_rows


BYTES_TO_GB = 1_000_000_000


def get_worker_id(cell_id, worker_count):
    cell_hash = hashlib.md5(
        cell_id.encode("utf-8")
    ).hexdigest()

    return int(cell_hash, 16) % worker_count


def process_cell_batch(rows, previous_counters):
    results = []

    for row in rows:

        cell_id = row["cell_id"]
        current_counter = row["dl_bytes_total"]

        if cell_id not in previous_counters:
            traffic_bytes = 0

        else:
            previous_counter = previous_counters[cell_id]

            if current_counter < previous_counter:
                traffic_bytes = current_counter
            else:
                traffic_bytes = current_counter - previous_counter

        previous_counters[cell_id] = current_counter

        row["traffic_bytes"] = traffic_bytes
        row["traffic_gb"] = traffic_bytes / BYTES_TO_GB

        results.append(row)

    return results


def worker_process(worker_id, input_queue, output_queue):

    # Keep counter history for the entire worker lifetime.
    previous_counters = {}
    processed_by_worker = 0

    batch = []

    while True:

        item = input_queue.get()

        if item is None:
            break

        batch.append(item)

        if len(batch) >= 1000:

            processed = process_cell_batch(
                batch,
                previous_counters
            )

            output_queue.put({
                "worker_id": worker_id,
                "records": processed
            })

            batch = []

    if batch:

        processed = process_cell_batch(
            batch,
            previous_counters
        )

        output_queue.put({
            "worker_id": worker_id,
            "records": processed
        })

    output_queue.put({
        "worker_id": worker_id,
        "finished": True
    })


def run_parallel_pipeline(worker_count=4):

    input_queues = [
        multiprocessing.Queue(maxsize=5)
        for _ in range(worker_count)
    ]

    output_queue = multiprocessing.Queue()

    workers = []

    for worker_id in range(worker_count):

        process = multiprocessing.Process(
            target=worker_process,
            args=(
                worker_id,
                input_queues[worker_id],
                output_queue
            )
        )

        process.start()
        workers.append(process)

    total_records = 0

    for row in stream_deduplicated_rows():

        worker_id = get_worker_id(
            row["cell_id"],
            worker_count
        )

        input_queues[worker_id].put(row)
        total_records += 1

    for queue in input_queues:
        queue.put(None)

    finished_workers = 0
    processed_records = 0
    total_traffic_gb = 0.0
    worker_counts = {
        worker_id: 0
        for worker_id in range(worker_count)
    }

    while finished_workers < worker_count:

        result = output_queue.get()

        if result.get("finished"):
            finished_workers += 1
            continue

        worker_id = result["worker_id"]
        for row in result["records"]:
            processed_records += 1
            total_traffic_gb += row["traffic_gb"]
            worker_counts[worker_id] += 1

    for process in workers:
        process.join()

    print("\nParallel pipeline completed.")
    print("Workers used:", worker_count)
    print("Records read:", total_records)
    print("Records processed:", processed_records)
    print("Total traffic (GB):", round(total_traffic_gb, 4))

    print("\nWorker distribution:")
    for worker_id, count in worker_counts.items():
        print(f"Worker {worker_id}: {count} records")


if __name__ == "__main__":

    multiprocessing.freeze_support()

    run_parallel_pipeline(worker_count=4)
