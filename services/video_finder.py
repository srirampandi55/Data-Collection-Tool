import os


RECORDINGS_ROOT = "recordings"


def _recordings_root():
    """Honor user-configured recordings folder, else default."""
    try:
        from services.settings_service import load_settings
        p = load_settings().get("recordings_path", RECORDINGS_ROOT)
        return p or RECORDINGS_ROOT
    except Exception:
        return RECORDINGS_ROOT


def find_videos(request_data):
    """
    Returns:

    [
        {
            "path": "...",
            "bay": "...",
            "camera": "..."
        }
    ]
    """

    recordings_root = _recordings_root()

    print("\n" + "=" * 80)
    print("VIDEO FINDER STARTED")
    print("=" * 80)

    print(
        f"Recordings Root : "
        f"{os.path.abspath(recordings_root)}"
    )

    if not os.path.isdir(recordings_root):

        print(
            f"[ERROR] Recordings folder "
            f"does not exist."
        )

        print(
            f"Expected Path : "
            f"{os.path.abspath(recordings_root)}"
        )

        return []

    found = []

    cameras_by_bay = request_data.get(
        "cameras",
        {}
    )

    print(
        f"Requested Bays : "
        f"{list(cameras_by_bay.keys())}"
    )

    if not cameras_by_bay:

        print(
            "[WARNING] No cameras selected."
        )

        return []

    for bay, cameras in cameras_by_bay.items():

        print("\n" + "-" * 80)

        print(
            f"Searching Bay : {bay}"
        )

        bay_variants = [
            bay,
            bay.replace(" ", "")
        ]

        bay_folder = None

        for variant in bay_variants:

            candidate = os.path.join(
                recordings_root,
                variant
            )

            print(
                f"Checking Folder : "
                f"{candidate}"
            )

            if os.path.isdir(candidate):

                bay_folder = candidate

                print(
                    f"✓ Bay Folder Found : "
                    f"{candidate}"
                )

                break

        if bay_folder is None:

            print(
                f"❌ Bay Folder Not Found "
                f"for {bay}"
            )

            continue

        for camera in cameras:

            print(
                f"\nSearching Camera : "
                f"{camera}"
            )

            folder = os.path.join(
                bay_folder,
                camera
            )

            print(
                f"Camera Folder : "
                f"{folder}"
            )

            if not os.path.isdir(folder):

                print(
                    f"❌ Camera Folder Missing"
                )

                continue

            try:

                files = os.listdir(folder)

                print(
                    f"Files Found : "
                    f"{len(files)}"
                )

            except OSError as exc:

                print(
                    f"[ERROR] Failed to "
                    f"read folder."
                )

                print(exc)

                continue

            video_count = 0

            for file in sorted(files):

                if not file.lower().endswith(
                    (".mp4", ".avi")
                ):
                    continue

                video_count += 1

                full_path = os.path.join(
                    folder,
                    file
                )

                found.append({
                    "path": full_path,
                    "bay": bay,
                    "camera": camera
                })

                print(
                    f"✓ VIDEO : {file}"
                )

            print(
                f"Video Count : "
                f"{video_count}"
            )

    print("\n" + "=" * 80)
    print("VIDEO FINDER SUMMARY")
    print("=" * 80)

    print(
        f"Total Videos Found : "
        f"{len(found)}"
    )

    if not found:

        print(
            "\n⚠ No videos found."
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
            "3. Recording folder empty"
        )

        print(
            "4. MP4 files missing"
        )

        print(
            "5. Recorder not running"
        )

    print("=" * 80)

    return found