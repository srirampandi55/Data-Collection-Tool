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


def _retention_days(cfg):
    """How many days of recordings to keep. 0 disables cleanup."""
    try:
        return max(0, int(cfg.get("recording", "retention_days",
                                   fallback="7")))
    except Exception:
        return 7


def _connection_timeout(cfg):
    """RTSP connection / reconnect timeout in seconds."""
    try:
        return max(1, int(cfg.get("recording",
                                   "connection_timeout_sec",
                                   fallback="5")))
    except Exception:
        return 5


def _recordings_root(cfg):
    """Where recordings are written. Reads from app_settings.json
    via settings_service; falls back to ./recordings."""
    try:
        from services.settings_service import load_settings
        path = load_settings().get("recordings_path", "recordings")
        if not os.path.isabs(path):
            path = os.path.join(BASE_DIR, path)
        return path
    except Exception:
        return RECORDINGS_ROOT


def _schedule_window(cfg):
    """
    Returns (start_minutes, end_minutes) tuple or None if 24/7.
    Empty / missing / malformed values = 24/7.
    """
    start = cfg.get("recording", "schedule_start", fallback="").strip()
    end = cfg.get("recording", "schedule_end", fallback="").strip()
    if not start or not end:
        return None

    def _parse(hhmm):
        parts = hhmm.split(":")
        if len(parts) != 2:
            return None
        try:
            h, m = int(parts[0]), int(parts[1])
            if 0 <= h <= 23 and 0 <= m <= 59:
                return h * 60 + m
        except ValueError:
            return None
        return None

    s = _parse(start)
    e = _parse(end)
    if s is None or e is None:
        return None
    return (s, e)


def _is_within_schedule(now, window):
    """
    True if 'now' (a datetime) is inside the window (start_min, end_min).
    Supports overnight windows (e.g. 22:00 - 06:00 wraps midnight).
    Returns True if window is None (24/7).
    """
    if window is None:
        return True
    s, e = window
    cur = now.hour * 60 + now.minute
    if s == e:
        return True  # zero-length window treated as always
    if s < e:
        return s <= cur < e
    # Wraps midnight
    return cur >= s or cur < e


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


def _camera_loop(bay, camera, rtsp_url, chunk_minutes, stop_event,
                 recordings_root=None, schedule_window=None,
                 reconnect_sec=None):
    """
    One thread per camera. Records into chunk files, honoring an
    optional daily schedule window.

    Args:
        recordings_root: override RECORDINGS_ROOT (else module default)
        schedule_window: (start_min, end_min) tuple or None for 24/7
        reconnect_sec: override the initial-retry wait (else 10s)
    """
    if recordings_root is None:
        recordings_root = RECORDINGS_ROOT
    if reconnect_sec is None:
        reconnect_sec = INITIAL_RETRY_WAIT_SEC

    out_folder = os.path.join(
        recordings_root, _bay_with_space(bay), camera
    )
    os.makedirs(out_folder, exist_ok=True)
    tag = f"[{bay}/{camera}]"

    while not stop_event.is_set():
        # Honor schedule before doing any expensive RTSP work
        if not _is_within_schedule(datetime.now(), schedule_window):
            print(f"{tag} Outside schedule window, sleeping 30s")
            stop_event.wait(30)
            continue

        print(f"{tag} Connecting to {rtsp_url}")
        cap = _open_stream(rtsp_url)
        if cap is None:
            print(f"{tag} Failed to open stream, retrying in "
                  f"{reconnect_sec}s")
            stop_event.wait(reconnect_sec)
            continue

        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if (fps is None or fps <= 0 or fps != fps
                or width <= 0 or height <= 0):
            print(f"{tag} Bad stream metadata, retrying")
            cap.release()
            stop_event.wait(reconnect_sec)
            continue

        print(f"{tag} Connected ({width}x{height} @ {fps:.1f} fps)")

        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        writer = None
        rotation_time = None

        try:
            while not stop_event.is_set():
                # Honor schedule mid-stream too. If we drift outside
                # the window, close the writer and break out of the
                # inner loop; the outer loop will sleep until we're
                # back inside the window.
                if not _is_within_schedule(datetime.now(),
                                            schedule_window):
                    print(f"{tag} Schedule window closed, "
                          f"stopping until next window")
                    break

                ret, frame = cap.read()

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
    retention_days = _retention_days(cfg)
    timeout_sec = _connection_timeout(cfg)
    schedule_window = _schedule_window(cfg)
    recordings_root = _recordings_root(cfg)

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
                args=(bay, camera_name, rtsp_url,
                      chunk_minutes, stop_event),
                kwargs={
                    "recordings_root": recordings_root,
                    "schedule_window": schedule_window,
                    "reconnect_sec": timeout_sec,
                },
                name=f"rec-{bay}-{camera_name}",
                daemon=True,
            )
            t.start()
            threads.append(t)

    # Retention cleanup thread
    if retention_days > 0:
        try:
            from services.retention import start_cleanup_loop
            cleanup_t = start_cleanup_loop(retention_days, stop_event)
            threads.append(cleanup_t)
        except Exception as exc:
            print(f"[recorder] Could not start retention cleanup: {exc}")
    else:
        print("[recorder] Retention cleanup disabled (retention_days=0)")

    sched_desc = "24/7" if schedule_window is None else (
        f"{schedule_window[0]//60:02d}:{schedule_window[0]%60:02d}"
        f" - {schedule_window[1]//60:02d}:{schedule_window[1]%60:02d}"
    )
    print(f"Started {len(threads)} recorder threads")
    print(f"  chunk_minutes  = {chunk_minutes}")
    print(f"  retention_days = {retention_days}")
    print(f"  timeout_sec    = {timeout_sec}")
    print(f"  schedule       = {sched_desc}")
    print(f"  recordings     = {recordings_root}")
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
