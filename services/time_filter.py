from datetime import datetime, timedelta
import os


def filter_videos(video_files, request_data):
    """
    Filters videos that overlap with the requested time window.

    Supports:
        .mp4
        .avi

    Assumption:
        Each recording file represents 1 hour of footage.

    Example:
        File:
            2026-06-04_10-00.mp4

        Covers:
            10:00 -> 11:00

        Request:
            10:05 -> 10:30

        Result:
            MATCH
    """

    print("\n" + "=" * 80)
    print("TIME FILTER STARTED")
    print("=" * 80)

    filtered = []

    try:

        request_start = datetime.strptime(
            f"{request_data['date']} {request_data['start_time']}",
            "%Y-%m-%d %H:%M"
        )

        request_end = datetime.strptime(
            f"{request_data['date']} {request_data['end_time']}",
            "%Y-%m-%d %H:%M"
        )

    except Exception as exc:

        print(
            f"[FILTER ERROR] "
            f"Invalid request date/time: {exc}"
        )

        return []

    print(f"Request Start : {request_start}")
    print(f"Request End   : {request_end}")

    if request_start >= request_end:

        print(
            "[FILTER ERROR] "
            "Start time must be before end time."
        )

        return []

    print(
        f"Videos Received : "
        f"{len(video_files)}"
    )

    if not video_files:

        print(
            "[FILTER WARNING] "
            "No videos received from video_finder."
        )

        return []

    for index, video in enumerate(video_files, start=1):

        filename = os.path.basename(video["path"])

        print("\n" + "-" * 80)
        print(f"Video {index}")
        print(f"Filename : {filename}")
        print(f"Path     : {video['path']}")

        try:

            # Supports .mp4 and .avi
            name, ext = os.path.splitext(filename)

            print(
                f"Extension : {ext}"
            )

            video_start = datetime.strptime(
                name,
                "%Y-%m-%d_%H-%M"
            )

            video_end = (
                video_start +
                timedelta(hours=1)
            )

            print(
                f"Video Window : "
                f"{video_start} -> {video_end}"
            )

            overlap = (
                video_start < request_end
                and
                video_end > request_start
            )

            print(
                f"Overlap Check : "
                f"{overlap}"
            )

            if overlap:

                item = dict(video)

                item["timestamp"] = video_start

                filtered.append(item)

                print(
                    f"✅ MATCHED : "
                    f"{filename}"
                )

            else:

                print(
                    f"❌ OUTSIDE RANGE : "
                    f"{filename}"
                )

        except Exception as exc:

            print(
                f"[FILTER ERROR] "
                f"Failed to parse "
                f"{filename}"
            )

            print(
                f"Reason : {exc}"
            )

    print("\n" + "=" * 80)
    print("TIME FILTER SUMMARY")
    print("=" * 80)

    print(
        f"Input Videos    : "
        f"{len(video_files)}"
    )

    print(
        f"Matched Videos  : "
        f"{len(filtered)}"
    )

    if not filtered:

        print(
            "\n⚠ No videos matched."
        )

        print(
            "Possible Causes:"
        )

        print(
            "1. Wrong Bay selected"
        )

        print(
            "2. Wrong Camera selected"
        )

        print(
            "3. Recording file missing"
        )

        print(
            "4. Filename format mismatch"
        )

        print(
            "5. Requested time outside recording range"
        )

    print("=" * 80)

    return filtered