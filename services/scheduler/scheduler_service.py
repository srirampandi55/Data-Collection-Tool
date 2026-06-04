import threading
import time

from datetime import datetime

from services.scheduler.job_store import (
    load_jobs,
    update_job_status
)

from services.collection_engine import run_collection


CHECK_INTERVAL = 5


def process_job(job):

    start_time = datetime.now()

    job_id = job["job_id"]
    request_data = job["request_data"]

    print("\n" + "=" * 80)
    print("JOB EXECUTION STARTED")
    print("=" * 80)

    print(f"Job ID          : {job_id}")
    print(f"Started At      : {start_time}")

    print(
        f"Collection Type : "
        f"{request_data.get('collection_type')}"
    )

    print(
        f"Date            : "
        f"{request_data.get('date')}"
    )

    print(
        f"Start Time      : "
        f"{request_data.get('start_time')}"
    )

    print(
        f"End Time        : "
        f"{request_data.get('end_time')}"
    )

    print(
        f"Bays            : "
        f"{request_data.get('bays', [])}"
    )

    print("=" * 80)

    def scheduler_progress(event, data):

        print(
            f"\n[EVENT] {event}"
        )

        if isinstance(data, dict):

            for key, value in data.items():

                print(
                    f"    {key}: {value}"
                )

        else:

            print(data)

    try:

        update_job_status(
            job_id,
            "RUNNING"
        )

        print(
            "\n[STATUS] RUNNING"
        )

        result = run_collection(
            request_data,
            progress_callback=scheduler_progress
        )

        videos_processed = result.get(
            "videos_processed",
            0
        )

        if videos_processed == 0:

            print(
                "\n[WARNING]"
            )

            print(
                "No videos processed."
            )

            print(
                "Marking job as FAILED."
            )

            update_job_status(
                job_id,
                "FAILED"
            )

            return

        update_job_status(
            job_id,
            "COMPLETED"
        )

        end_time = datetime.now()

        duration = (
            end_time -
            start_time
        ).total_seconds()

        print("\n" + "=" * 80)
        print("JOB COMPLETED")
        print("=" * 80)

        print(
            f"Videos Processed : "
            f"{videos_processed}"
        )

        print(
            f"Frames Extracted : "
            f"{result.get('frames_extracted', 0)}"
        )

        print(
            f"Chunks Saved     : "
            f"{result.get('chunks_saved', 0)}"
        )

        print(
            f"Annotated Saved  : "
            f"{result.get('annotated_saved', 0)}"
        )

        print(
            f"Output Folder    : "
            f"{result.get('run_folder')}"
        )

        print(
            f"Duration(sec)    : "
            f"{round(duration, 2)}"
        )

        print("=" * 80)

    except Exception as exc:

        print("\n" + "=" * 80)
        print("JOB FAILED")
        print("=" * 80)

        print(exc)

        update_job_status(
            job_id,
            "FAILED"
        )
def scheduler_loop():

    while True:

        try:

            jobs = load_jobs()

            now = datetime.now()

            waiting = 0
            running = 0
            completed = 0
            failed = 0

            print("\n" + "=" * 80)
            print("SCHEDULER HEARTBEAT")
            print("=" * 80)

            print(
                f"Current Time : "
                f"{now}"
            )

            print(
                f"Total Jobs   : "
                f"{len(jobs)}"
            )

            for job in jobs:

                status = job.get(
                    "status",
                    "UNKNOWN"
                )

                if status == "WAITING":
                    waiting += 1

                elif status == "RUNNING":
                    running += 1

                elif status == "COMPLETED":
                    completed += 1

                elif status == "FAILED":
                    failed += 1

            print(
                f"WAITING   : {waiting}"
            )

            print(
                f"RUNNING   : {running}"
            )

            print(
                f"COMPLETED : {completed}"
            )

            print(
                f"FAILED    : {failed}"
            )

            print("=" * 80)

            for job in jobs:

                if job["status"] != "WAITING":
                    continue

                request_data = job["request_data"]

                end_time = datetime.strptime(
                    f"{request_data['date']} "
                    f"{request_data['end_time']}",
                    "%Y-%m-%d %H:%M"
                )
                print("\n----- TIME CHECK -----")
                print(f"Current Time : {now}")
                print(f"End Time     : {end_time}")
                print(f"Comparison   : {now >= end_time}")
                print("----------------------")
                if now >= end_time:

                    print(
                        f"\nReady To Execute:"
                    )

                    print(
                        f"{job['job_id']}"
                    )

                    process_job(job)

        except Exception as exc:

            print(
                "\n[SCHEDULER ERROR]"
            )

            print(exc)

        time.sleep(CHECK_INTERVAL)
def start_scheduler():

    scheduler_thread = threading.Thread(
        target=scheduler_loop,
        daemon=True
    )

    scheduler_thread.start()

    print(
        "Scheduler Started"
    )