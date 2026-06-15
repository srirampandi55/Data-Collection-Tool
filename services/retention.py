"""
Recording retention: delete .mp4 / .avi chunks older than retention_days.

Runs as a daemon thread inside the recorder service. Walks the
configured recordings_path tree, checks each file's mtime, deletes
anything older than the cutoff.

Honors the user-configured recordings_path from app_settings.json
(falls back to ./recordings if settings can't be read).
"""
import os
import time
import threading
from datetime import datetime, timedelta


DEFAULT_RECORDINGS_ROOT = "recordings"

# How often the cleanup loop wakes up
CLEANUP_INTERVAL_SEC = 3600  # 1 hour


def _recordings_path():
    """Honor user-configured recordings folder, else default."""
    try:
        from services.settings_service import load_settings
        p = load_settings().get("recordings_path",
                                DEFAULT_RECORDINGS_ROOT)
        return p or DEFAULT_RECORDINGS_ROOT
    except Exception:
        return DEFAULT_RECORDINGS_ROOT


def _scan_old_files(retention_days):
    """
    Returns a list of (path, mtime, size) for files older than the
    cutoff. Walks the recordings tree breadth-first.
    """
    if retention_days <= 0:
        return []

    root = _recordings_path()
    if not os.path.isdir(root):
        return []

    cutoff = datetime.now() - timedelta(days=retention_days)
    cutoff_ts = cutoff.timestamp()

    old = []
    for dir_root, _dirs, files in os.walk(root):
        for f in files:
            if not f.lower().endswith((".mp4", ".avi")):
                continue
            path = os.path.join(dir_root, f)
            try:
                st = os.stat(path)
                if st.st_mtime < cutoff_ts:
                    old.append((path, st.st_mtime, st.st_size))
            except OSError:
                continue
    return old


def run_cleanup_once(retention_days):
    """
    One-shot scan + delete. Returns (deleted_count, freed_bytes).
    Safe to call from anywhere.
    """
    if retention_days <= 0:
        return (0, 0)

    deleted = 0
    freed = 0
    for path, mtime, size in _scan_old_files(retention_days):
        try:
            os.remove(path)
            deleted += 1
            freed += size
            age_days = (
                datetime.now() - datetime.fromtimestamp(mtime)
            ).days
            print(
                f"[retention] Deleted {path} "
                f"(age={age_days}d, size={size/1e6:.1f} MB)"
            )
        except OSError as exc:
            print(f"[retention] Could not delete {path}: {exc}")

    if deleted:
        print(
            f"[retention] Done - removed {deleted} files, "
            f"freed {freed/1e9:.2f} GB"
        )
    return (deleted, freed)


def start_cleanup_loop(retention_days, stop_event):
    """
    Spawn a daemon thread that runs run_cleanup_once() every hour.
    Stops cleanly when stop_event is set. Returns the Thread object.
    """
    def _loop():
        # Run once on startup
        try:
            run_cleanup_once(retention_days)
        except Exception as exc:
            print(f"[retention] Initial cleanup failed: {exc}")

        while not stop_event.is_set():
            # Sleep in 1-second slices for responsive shutdown
            slept = 0
            while slept < CLEANUP_INTERVAL_SEC and not stop_event.is_set():
                time.sleep(1)
                slept += 1
            if stop_event.is_set():
                break
            try:
                run_cleanup_once(retention_days)
            except Exception as exc:
                print(f"[retention] Cleanup failed: {exc}")

    t = threading.Thread(
        target=_loop, name="retention-cleanup", daemon=True
    )
    t.start()
    print(
        f"[retention] Cleanup thread started "
        f"(retention_days={retention_days}, "
        f"path={_recordings_path()}, "
        f"interval={CLEANUP_INTERVAL_SEC}s)"
    )
    return t
