import cv2
import os


def save_video_chunks(
        video_path,
        output_folder,
        chunk_minutes,
        filename_prefix="chunk"
):
    """
    Split a video into clips of length chunk_minutes.

    Returns:
        List of saved chunk paths.
    """

    print("\n" + "=" * 80)
    print("VIDEO CHUNKER STARTED")
    print("=" * 80)

    print(f"Input Video  : {video_path}")
    print(f"Output Folder: {output_folder}")
    print(f"Chunk Minutes: {chunk_minutes}")

    if not os.path.exists(video_path):

        print(
            f"[ERROR] Video does not exist:\n"
            f"{video_path}"
        )

        return []

    try:
        minutes = int(chunk_minutes)

    except (TypeError, ValueError):

        print(
            f"[WARNING] Invalid chunk size "
            f"'{chunk_minutes}'"
        )

        minutes = 5

    if minutes <= 0:

        print(
            "[WARNING] Chunk size <= 0. "
            "Using 5 minutes."
        )

        minutes = 5

    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():

        print(
            f"[ERROR] Unable to open video:\n"
            f"{video_path}"
        )

        return []

    fps = cap.get(cv2.CAP_PROP_FPS)

    width = int(
        cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    )

    height = int(
        cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    )

    total_frames = int(
        cap.get(cv2.CAP_PROP_FRAME_COUNT)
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
        or width <= 0
        or height <= 0
    ):

        print(
            "[ERROR] Invalid video metadata."
        )

        cap.release()

        return []

    frames_per_chunk = max(
        1,
        int(fps * 60 * minutes)
    )

    expected_chunks = (
        total_frames // frames_per_chunk
    ) + 1

    print(
        f"Frames/Chunk : "
        f"{frames_per_chunk}"
    )

    print(
        f"Expected Chunks : "
        f"{expected_chunks}"
    )

    os.makedirs(
        output_folder,
        exist_ok=True
    )

    fourcc = cv2.VideoWriter_fourcc(
        *"mp4v"
    )

    saved_paths = []

    writer = None

    frame_index = 0

    current_chunk = 0

    try:

        while True:

            ret, frame = cap.read()

            if not ret:

                print(
                    "\nReached End Of Video"
                )

                break

            if (
                frame_index %
                frames_per_chunk
                == 0
            ):

                if writer is not None:

                    writer.release()

                    print(
                        f"✓ Chunk Saved "
                        f"({current_chunk})"
                    )

                chunk_path = os.path.join(
                    output_folder,
                    f"{filename_prefix}_"
                    f"{len(saved_paths)}.mp4"
                )

                print(
                    f"\nCreating Chunk "
                    f"{current_chunk + 1}"
                )

                print(
                    f"Path: {chunk_path}"
                )

                writer = cv2.VideoWriter(
                    chunk_path,
                    fourcc,
                    fps,
                    (width, height)
                )

                if not writer.isOpened():

                    print(
                        f"[ERROR] Could not "
                        f"create writer:\n"
                        f"{chunk_path}"
                    )

                    break

                saved_paths.append(
                    chunk_path
                )

                current_chunk += 1

            writer.write(frame)

            frame_index += 1

        print(
            f"\nFrames Processed : "
            f"{frame_index}"
        )

    except Exception as exc:

        print(
            "\n[CHUNKER ERROR]"
        )

        print(exc)

    finally:

        if writer is not None:
            writer.release()

        cap.release()

    print("\n" + "=" * 80)
    print("VIDEO CHUNKER SUMMARY")
    print("=" * 80)

    print(
        f"Chunks Created : "
        f"{len(saved_paths)}"
    )

    for chunk in saved_paths:

        exists = os.path.exists(
            chunk
        )

        print(
            f"{'✓' if exists else '✗'} "
            f"{chunk}"
        )

    if not saved_paths:

        print(
            "\n⚠ No chunks generated."
        )

        print(
            "Possible Causes:"
        )

        print(
            "1. Corrupted video"
        )

        print(
            "2. Empty recording"
        )

        print(
            "3. OpenCV codec issue"
        )

        print(
            "4. Video writer failed"
        )

    print("=" * 80)

    return saved_paths