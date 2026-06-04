"""
24/7 RTSP recorder.

Reads cameras.ini -> for each [BayN] section, spawns one thread per
camera (truck + conveyor) that:
  - opens the RTSP stream
  - writes recordings/Bay N/<camera>/YYYY-MM-DD_HH-MM.mp4
  - rotates the file every chunk_minutes (default 60)
  - auto-reconnects on stream drop

Run with:  python -m services.recorder_service
"""
import os
import time
import threading
import configparser
from datetime import datetime, timedelta

import cv2

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

RECORDINGS_ROOT = os.path.join(
    BASE_DIR,
    "recordings"
)

CONFIG_PATH = os.path.join(
    BASE_DIR,
    "config",
    "cameras.ini"
)

RECONNECT_WAIT_SEC = 5
INITIAL_RETRY_WAIT_SEC = 10


def _bay_with_space(name):
    """'Bay1' -> 'Bay 1'. Pass-through if already spaced."""
    if name.startswith("Bay ") or not name.startswith("Bay"):
        return name
    rest = name[3:]
    if rest.isdigit():
        return f"Bay {rest}"
    return name


def _load_config():
    cfg = configparser.ConfigParser()
    if os.path.exists(CONFIG_PATH):
        cfg.read(CONFIG_PATH)
    return cfg


def _chunk_minutes(cfg):
    try:
        return max(1, int(cfg.get("recording", "chunk_minutes",
                                   fallback="60")))
    except Exception:
        return 60


def _chunk_filename_for(now, chunk_minutes):
    minutes_since_midnight = now.hour * 60 + now.minute
    floor = (minutes_since_midnight // chunk_minutes) * chunk_minutes
    floored = now.replace(
        hour=floor // 60, minute=floor % 60, second=0, microsecond=0
    )
    return floored.strftime("%Y-%m-%d_%H-%M") + ".avi"


def _next_rotation_time(now, chunk_minutes):
    minutes_since_midnight = now.hour * 60 + now.minute
    floor = (minutes_since_midnight // chunk_minutes) * chunk_minutes
    floor_dt = now.replace(
        hour=floor // 60, minute=floor % 60, second=0, microsecond=0
    )
    return floor_dt + timedelta(minutes=chunk_minutes)


def _open_stream(rtsp_url):
    cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
    if not cap.isOpened():
        return None
    return cap


def _camera_loop(bay, camera, rtsp_url, chunk_minutes, stop_event):
    out_folder = os.path.join(RECORDINGS_ROOT, _bay_with_space(bay), camera)
    os.makedirs(out_folder, exist_ok=True)
    tag = f"[{bay}/{camera}]"

    while not stop_event.is_set():
        print(f"{tag} Connecting to {rtsp_url}")
        cap = _open_stream(rtsp_url)
        if cap is None:
            print(f"{tag} Failed to open stream, retrying in "
                  f"{INITIAL_RETRY_WAIT_SEC}s")
            stop_event.wait(INITIAL_RETRY_WAIT_SEC)
            continue

        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if (fps is None or fps <= 0 or fps != fps
                or width <= 0 or height <= 0):
            print(f"{tag} Bad stream metadata, retrying")
            cap.release()
            stop_event.wait(INITIAL_RETRY_WAIT_SEC)
            continue

        print(f"{tag} Connected ({width}x{height} @ {fps:.1f} fps)")

        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        writer = None
        rotation_time = None

        try:
            while not stop_event.is_set():
                ret, frame = cap.read()
                if writer is None:
                    print(
                    f"{tag} Connected "
                    f"({width}x{height} @ {fps:.1f} fps)"
                )
                    
                if not ret:
                    print(f"{tag} Stream dropped, reconnecting")
                    break

                now = datetime.now()
                if writer is None or now >= rotation_time:
                    if writer is not None:
                        writer.release()
                    fname = _chunk_filename_for(now, chunk_minutes)

                    path = os.path.join(
                        out_folder,
                        fname
                    )

                    print("\n" + "=" * 80)
                    print(f"{tag} OUTPUT FILE")
                    print("=" * 80)
                    print(f"Relative Path : {path}")
                    print(f"Absolute Path : {os.path.abspath(path)}")
                    print("=" * 80)

                    writer = cv2.VideoWriter(
                        path, fourcc, fps, (width, height)
                    )

                    print(
                        f"{tag} Writer Opened : "
                        f"{writer.isOpened()}"
                    )
                    if not writer.isOpened():
                        print(f"{tag} Could not open writer for {path}")
                        break
                    rotation_time = _next_rotation_time(now, chunk_minutes)
                    print(f"{tag} Writing {path} until "
                          f"{rotation_time.strftime('%H:%M')}")
                writer.write(frame)
        finally:
             if writer is not None:

                    print(
                        f"{tag} Closing video file..."
                    )

                    writer.release()

                    print(
                        f"{tag} Video finalized."
                    )

                    cap.release()

        if not stop_event.is_set():
            stop_event.wait(RECONNECT_WAIT_SEC)

    print(f"{tag} Stopped")


def start_recording():
    cfg = _load_config()
    chunk_minutes = _chunk_minutes(cfg)

    stop_event = threading.Event()
    threads = []

    for section in cfg.sections():
        if section == "recording":
            continue
        bay = section
        for camera_name in ("truck", "conveyor"):
            if not cfg.has_option(bay, camera_name):
                continue
            rtsp_url = cfg.get(bay, camera_name).strip()
            if not rtsp_url:
                continue

            t = threading.Thread(
                target=_camera_loop,
                args=(bay, camera_name, rtsp_url, chunk_minutes, stop_event),
                name=f"rec-{bay}-{camera_name}",
                daemon=True,
            )
            t.start()
            threads.append(t)

    print(f"Started {len(threads)} recorder threads "
          f"(chunk_minutes={chunk_minutes})")
    return threads, stop_event


def main():
    threads, stop_event = start_recording()
    if not threads:
        print("No cameras configured in cameras.ini - nothing to do.")
        return
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down...")
        stop_event.set()
        for t in threads:
            t.join(timeout=10)
        print("All recorders stopped.")


if __name__ == "__main__":
    main()
