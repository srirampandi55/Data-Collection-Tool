import cv2
import os


def extract_frames(
        video_path,
        output_folder,
        frames_per_minute,
        filename_prefix="frame"
):
    """
    Extract frames at target Frames Per Minute (FPM).

    Returns:
        List[str] of saved image paths.
    """

    print("\n" + "=" * 80)
    print("IMAGE EXTRACTION STARTED")
    print("=" * 80)

    print(f"Input Video   : {video_path}")
    print(f"Output Folder : {output_folder}")
    print(f"Requested FPM : {frames_per_minute}")

    if not os.path.exists(video_path):

        print(
            f"[ERROR] Video not found:\n"
            f"{video_path}"
        )

        return []

    try:

        fpm = int(frames_per_minute)

    except (TypeError, ValueError):

        print(
            f"[WARNING] Invalid FPM "
            f"'{frames_per_minute}'"
        )

        fpm = 1

    if fpm <= 0:

        print(
            "[WARNING] FPM <= 0. "
            "Using 1."
        )

        fpm = 1

    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():

        print(
            f"[ERROR] Unable to open video:\n"
            f"{video_path}"
        )

        return []

    fps = cap.get(
        cv2.CAP_PROP_FPS
    )

    width = int(
        cap.get(
            cv2.CAP_PROP_FRAME_WIDTH
        )
    )

    height = int(
        cap.get(
            cv2.CAP_PROP_FRAME_HEIGHT
        )
    )

    total_frames = int(
        cap.get(
            cv2.CAP_PROP_FRAME_COUNT
        )
    )

    duration_seconds = (
        total_frames / fps
        if fps > 0 else 0
    )

    print("\nVideo Metadata")
    print("-" * 40)

    print(f"FPS          : {fps}")
    print(f"Width        : {width}")
    print(f"Height       : {height}")
    print(f"Total Frames : {total_frames}")

    print(
        f"Duration(sec): "
        f"{round(duration_seconds, 2)}"
    )

    if (
        fps is None
        or fps <= 0
        or fps != fps
    ):

        print(
            "[ERROR] Invalid FPS."
        )

        cap.release()

        return []

    frame_interval = max(
        1,
        int(
            (fps * 60) / fpm
        )
    )

    expected_frames = max(
        1,
        total_frames // frame_interval
    )

    print(
        f"Frame Interval : "
        f"{frame_interval}"
    )

    print(
        f"Expected Images : "
        f"{expected_frames}"
    )

    os.makedirs(
        output_folder,
        exist_ok=True
    )

    count = 0

    saved_paths = []

    failed_writes = 0

    try:

        while True:

            ret, frame = cap.read()

            if not ret:

                print(
                    "\nReached End Of Video"
                )

                break

            if (
                count %
                frame_interval
                == 0
            ):

                output_path = os.path.join(
                    output_folder,
                    f"{filename_prefix}_"
                    f"{len(saved_paths)}.jpg"
                )

                try:

                    success = cv2.imwrite(
                        output_path,
                        frame
                    )

                    if success:

                        saved_paths.append(
                            output_path
                        )

                        if (
                            len(saved_paths)
                            <= 5
                        ):

                            print(
                                f"✓ Saved: "
                                f"{os.path.basename(output_path)}"
                            )

                    else:

                        failed_writes += 1

                        print(
                            f"[ERROR] Failed "
                            f"to save image:\n"
                            f"{output_path}"
                        )

                except Exception as exc:

                    failed_writes += 1

                    print(
                        f"[ERROR] Write failed:\n"
                        f"{output_path}"
                    )

                    print(exc)

            count += 1

    except Exception as exc:

        print(
            "\n[EXTRACTOR ERROR]"
        )

        print(exc)

    finally:

        cap.release()

    print("\n" + "=" * 80)
    print("IMAGE EXTRACTION SUMMARY")
    print("=" * 80)

    print(
        f"Frames Read     : "
        f"{count}"
    )

    print(
        f"Images Saved    : "
        f"{len(saved_paths)}"
    )

    print(
        f"Failed Writes   : "
        f"{failed_writes}"
    )

    if saved_paths:

        print(
            f"Output Folder   : "
            f"{output_folder}"
        )

    else:

        print(
            "\n⚠ No images generated."
        )

        print(
            "Possible Causes:"
        )

        print(
            "1. Corrupted video"
        )

        print(
            "2. Invalid FPS"
        )

        print(
            "3. Empty recording"
        )

        print(
            "4. Write permission issue"
        )

    print("=" * 80)

    return saved_paths