"""
ROI store + applier.

ROIs are saved in config/rois.json as:
  {"<Bay>/<camera>": [x1, y1, x2, y2], ...}
Coordinates are in the source image's pixel space.
"""
import json
import os
import cv2


ROI_FILE = "config/rois.json"


def _load_all():
    if not os.path.exists(ROI_FILE):
        return {}
    try:
        with open(ROI_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def _save_all(data):
    os.makedirs(os.path.dirname(ROI_FILE), exist_ok=True)
    with open(ROI_FILE, "w") as f:
        json.dump(data, f, indent=2)


def _key(bay, camera):
    return f"{bay}/{camera}"


def get_roi(bay, camera):
    """Returns (x1,y1,x2,y2) tuple or None."""
    data = _load_all()
    roi = data.get(_key(bay, camera))
    if roi and len(roi) == 4:
        return tuple(int(v) for v in roi)
    return None


def set_roi(bay, camera, x1, y1, x2, y2):
    data = _load_all()
    data[_key(bay, camera)] = [int(x1), int(y1), int(x2), int(y2)]
    _save_all(data)


def clear_roi(bay, camera):
    data = _load_all()
    data.pop(_key(bay, camera), None)
    _save_all(data)


def crop_to_roi(image_path, roi):
    """
    Overwrite the image file with its ROI crop.
    No-op if roi is None or invalid.
    """
    if roi is None:
        return False
    x1, y1, x2, y2 = roi
    img = cv2.imread(image_path)
    if img is None:
        return False
    h, w = img.shape[:2]
    x1 = max(0, min(x1, w))
    x2 = max(0, min(x2, w))
    y1 = max(0, min(y1, h))
    y2 = max(0, min(y2, h))
    if x2 <= x1 or y2 <= y1:
        return False
    cropped = img[y1:y2, x1:x2]
    cv2.imwrite(image_path, cropped)
    return True


def sample_frame_from_video(video_path, output_path):
    """Read one frame from the video and save it as a JPG."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return False
    ret, frame = cap.read()
    cap.release()
    if not ret:
        return False
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    cv2.imwrite(output_path, frame)
    return True
