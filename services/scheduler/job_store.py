import json
import os
from datetime import datetime

JOB_FILE = os.path.join(
    os.path.dirname(__file__),
    "jobs.json"
)


def load_jobs():

    if not os.path.exists(JOB_FILE):
        return []

    with open(JOB_FILE, "r") as f:
        data = json.load(f)

    return data.get("jobs", [])


def save_jobs(jobs):

    with open(JOB_FILE, "w") as f:
        json.dump(
            {"jobs": jobs},
            f,
            indent=4
        )


def add_job(request_data):

    jobs = load_jobs()

    job = {
        "job_id": f"JOB_{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "status": "WAITING",
        "created_at": datetime.now().isoformat(),
        "request_data": request_data
    }

    jobs.append(job)

    save_jobs(jobs)

    return job


def update_job_status(job_id, status):

    jobs = load_jobs()

    for job in jobs:

        if job["job_id"] == job_id:
            job["status"] = status
            break

    save_jobs(jobs)