"""
Quick RTSP connectivity check. Used to show a green/red status dot
next to each bay before the user selects cameras.
"""
import cv2
import threading


def _default_timeout():
    """Read user-configured connection timeout, else fall back to 3.0."""
    try:
        from services.settings_service import load_settings
        return float(load_settings().get("connection_timeout_sec", 3))
    except Exception:
        return 3.0


def probe_rtsp(rtsp_url, timeout_sec=None):
    """
    Try to open the stream and read one frame. Returns True/False.
    If timeout_sec is None, uses the user-configured timeout.
    """
    if timeout_sec is None:
        timeout_sec = _default_timeout()
    result = {"ok": False}

    def _do():
        cap = None
        try:
            cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
            if cap.isOpened():
                ret, _ = cap.read()
                result["ok"] = bool(ret)
        except Exception:
            result["ok"] = False
        finally:
            if cap is not None:
                cap.release()

    t = threading.Thread(target=_do, daemon=True)
    t.start()
    t.join(timeout_sec)
    return result["ok"]


def probe_bay(rtsp_truck=None, rtsp_conveyor=None, timeout_sec=3.0):
    """
    Probe both cameras of a bay in parallel.
    Returns: {"truck": True/False/None, "conveyor": True/False/None}
    """
    out = {"truck": None, "conveyor": None}
    threads = []

    def _set(key, url):
        out[key] = probe_rtsp(url, timeout_sec)

    if rtsp_truck:
        t = threading.Thread(target=_set, args=("truck", rtsp_truck),
                             daemon=True)
        t.start()
        threads.append(t)
    if rtsp_conveyor:
        t = threading.Thread(target=_set, args=("conveyor", rtsp_conveyor),
                             daemon=True)
        t.start()
        threads.append(t)

    for t in threads:
        t.join(timeout_sec + 0.5)
    return out


def bay_status(rtsp_truck=None, rtsp_conveyor=None, timeout_sec=3.0):
    """
    Roll the per-camera result up to a single status for the bay:
      "ok"      - at least one camera is reachable
      "down"    - all configured cameras are unreachable
      "unknown" - no URLs configured for this bay
    """
    if not rtsp_truck and not rtsp_conveyor:
        return "unknown"
    cams = probe_bay(rtsp_truck, rtsp_conveyor, timeout_sec)
    reachable = [v for v in cams.values() if v is True]
    if reachable:
        return "ok"
    return "down"
