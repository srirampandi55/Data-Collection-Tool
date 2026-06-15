"""
App settings store. Persists to config/app_settings.json.

Keys (all optional - missing ones fall back to DEFAULTS):
    theme_mode             str   - "dark" or "light"
    default_fpm            int   - default Frames Per Minute (image mode)
    default_chunk_size     int   - default chunk size minutes (video mode)
    recorder_chunk_minutes int   - mirrors cameras.ini [recording] chunk_minutes
    retention_days         int   - auto-delete recordings older than this
    recordings_path        str   - where recorder writes (default "recordings")
    outputs_path           str   - where collections go (default "outputs/collections")
    connection_timeout_sec int   - RTSP probe + reconnect timeout (default 5)
    schedule_start         str   - "HH:MM" daily recording window start ("" = always)
    schedule_end           str   - "HH:MM" daily recording window end   ("" = always)
"""
import json
import os
import configparser


SETTINGS_FILE = "config/app_settings.json"
CAMERAS_INI = "config/cameras.ini"

DEFAULTS = {
    "theme_mode": "dark",
    "default_fpm": 5,
    "default_chunk_size": 5,
    "recorder_chunk_minutes": 60,
    "retention_days": 7,
    "recordings_path": "recordings",
    "outputs_path": "outputs/collections",
    "connection_timeout_sec": 5,
    "schedule_start": "",   # empty = 24/7
    "schedule_end": "",
}


def load_settings():
    if not os.path.exists(SETTINGS_FILE):
        return dict(DEFAULTS)
    try:
        with open(SETTINGS_FILE) as f:
            data = json.load(f)
        merged = dict(DEFAULTS)
        merged.update({k: data.get(k, v) for k, v in DEFAULTS.items()})
        return merged
    except Exception:
        return dict(DEFAULTS)


def save_settings(settings):
    """
    Persist settings to JSON and mirror recorder-related fields into
    cameras.ini so the recorder picks them up next start.
    """
    os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)

    # Merge with defaults so we never write an incomplete file
    merged = dict(DEFAULTS)
    merged.update(settings or {})

    with open(SETTINGS_FILE, "w") as f:
        json.dump(merged, f, indent=2)

    _sync_recording_section(
        chunk_minutes=_int(merged.get("recorder_chunk_minutes"), 60),
        retention_days=_int(merged.get("retention_days"), 7),
        timeout_sec=_int(merged.get("connection_timeout_sec"), 5),
        schedule_start=str(merged.get("schedule_start", "")).strip(),
        schedule_end=str(merged.get("schedule_end", "")).strip(),
    )


def _int(value, fallback):
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _sync_recording_section(chunk_minutes, retention_days, timeout_sec,
                             schedule_start, schedule_end):
    """Mirror recorder-affecting settings into cameras.ini [recording]."""
    cfg = configparser.ConfigParser()
    if os.path.exists(CAMERAS_INI):
        cfg.read(CAMERAS_INI)
    if not cfg.has_section("recording"):
        cfg.add_section("recording")

    cfg.set("recording", "chunk_minutes", str(chunk_minutes))
    cfg.set("recording", "retention_days", str(retention_days))
    cfg.set("recording", "connection_timeout_sec", str(timeout_sec))
    # Empty string = always recording
    cfg.set("recording", "schedule_start", schedule_start)
    cfg.set("recording", "schedule_end", schedule_end)

    with open(CAMERAS_INI, "w") as f:
        cfg.write(f)


# Backwards-compat shim (old code might still import this)
def _sync_recorder_chunk(chunk_minutes, retention_days=None):
    _sync_recording_section(
        chunk_minutes=chunk_minutes,
        retention_days=retention_days if retention_days is not None else 7,
        timeout_sec=5,
        schedule_start="",
        schedule_end="",
    )
