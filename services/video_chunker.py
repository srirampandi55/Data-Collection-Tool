import cv2
import os


def save_video_chunks(
        video_path,
        output_folder,
        chunk_minutes,
        filename_prefix="chunk",
        roi=None
):
    """
    Split a video into clips of length chunk_minutes.

    If roi is given as (x1, y1, x2, y2) in source-resolution pixels,
    each chunk is written cropped to that region only.

    Returns:
        List of saved chunk paths.
    """

    print("\n" + "=" * 80)
    print("VIDEO CHUNKER STARTED")
    print("=" * 80)

    print(f"Input Video  : {video_path}")
    print(f"Output Folder: {output_folder}")
    print(f"Chunk Minutes: {chunk_minutes}")
    print(f"ROI          : {roi if roi else '(none - full frame)'}")

    if not os.path.exists(video_path):
        print(f"[ERROR] Video does not exist:\n{video_path}")
        return []

    try:
        minutes = int(chunk_minutes)
    except (TypeError, ValueError):
        print(f"[WARNING] Invalid chunk size '{chunk_minutes}'")
        minutes = 5

    if minutes <= 0:
        print("[WARNING] Chunk size <= 0. Using 5 minutes.")
        minutes = 5

    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        print(f"[ERROR] Unable to open video:\n{video_path}")
        return []

    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    print("\nVideo Metadata")
    print("-" * 40)
    print(f"FPS    : {fps}")
    print(f"Source : {width}x{height}")
    print(f"Frames : {total_frames}")

    if (
        fps is None
        or fps <= 0
        or fps != fps
        or width <= 0
        or height <= 0
    ):
        print("[ERROR] Invalid video metadata.")
        cap.release()
        return []

    # Compute crop rect and the output writer's dimensions
    if roi is not None and len(roi) == 4:
        x1, y1, x2, y2 = roi
        x1 = max(0, min(int(x1), width))
        x2 = max(0, min(int(x2), width))
        y1 = max(0, min(int(y1), height))
        y2 = max(0, min(int(y2), height))
        if x2 - x1 < 2 or y2 - y1 < 2:
            print("[WARNING] ROI too small or invalid - "
                  "falling back to full frame.")
            crop = None
            out_w, out_h = width, height
        else:
            crop = (x1, y1, x2, y2)
            out_w, out_h = x2 - x1, y2 - y1
            print(f"Cropping to ROI : ({x1},{y1}) -> ({x2},{y2}) "
                  f"= {out_w}x{out_h}")
    else:
        crop = None
        out_w, out_h = width, height

    frames_per_chunk = max(1, int(fps * 60 * minutes))

    os.makedirs(output_folder, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")

    saved_paths = []
    writer = None
    frame_index = 0
    current_chunk = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("\nReached End Of Video")
                break

            if crop is not None:
                x1, y1, x2, y2 = crop
                frame = frame[y1:y2, x1:x2]

            if frame_index % frames_per_chunk == 0:
                if writer is not None:
                    writer.release()
                    print(f"✓ Chunk Saved ({current_chunk})")

                chunk_path = os.path.join(
                    output_folder,
                    f"{filename_prefix}_{len(saved_paths)}.mp4"
                )
                print(f"\nCreating Chunk {current_chunk + 1}")
                print(f"Path: {chunk_path}")

                writer = cv2.VideoWriter(
                    chunk_path, fourcc, fps, (out_w, out_h)
                )

                if not writer.isOpened():
                    print(f"[ERROR] Could not create writer:\n{chunk_path}")
                    break

                saved_paths.append(chunk_path)
                current_chunk += 1

            writer.write(frame)
            frame_index += 1

        print(f"\nFrames Processed : {frame_index}")

    except Exception as exc:
        print("\n[CHUNKER ERROR]")
        print(exc)

    finally:
        if writer is not None:
            writer.release()
        cap.release()

    print("\n" + "=" * 80)
    print("VIDEO CHUNKER SUMMARY")
    print("=" * 80)
    print(f"Chunks Created : {len(saved_paths)}")
    for chunk in saved_paths:
        exists = os.path.exists(chunk)
        print(f"{'✓' if exists else '✗'} {chunk}")

    if not saved_paths:
        print("\n⚠ No chunks generated.")
        print("Possible Causes:")
        print("1. Corrupted video")
        print("2. Empty recording")
        print("3. OpenCV codec issue")
        print("4. Video writer failed")

    print("=" * 80)
    return saved_paths
