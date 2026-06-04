"""
App settings store. Persists to config/app_settings.json.

Currently tracked:
    default_fpm           int   - default Frames Per Minute for image mode
    default_chunk_size    int   - default chunk size (minutes) for video mode
    recorder_chunk_minutes int  - mirrors cameras.ini [recording] chunk_minutes
"""
import json
import os
import configparser


SETTINGS_FILE = "config/app_settings.json"
CAMERAS_INI = "config/cameras.ini"

DEFAULTS = {
    "default_fpm": 5,
    "default_chunk_size": 5,
    "recorder_chunk_minutes": 60,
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
    os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=2)
    # Also mirror recorder_chunk_minutes into cameras.ini so the
    # recorder picks it up without a restart of any other process
    _sync_recorder_chunk(int(settings.get("recorder_chunk_minutes", 60)))


def _sync_recorder_chunk(chunk_minutes):
    cfg = configparser.ConfigParser()
    if os.path.exists(CAMERAS_INI):
        cfg.read(CAMERAS_INI)
    if not cfg.has_section("recording"):
        cfg.add_section("recording")
    cfg.set("recording", "chunk_minutes", str(chunk_minutes))
    with open(CAMERAS_INI, "w") as f:
        cfg.write(f)
