"""
Model registry + router.

Convention:
    Checkbox "Truck Detection"    -> key "truck_detection"
                                  -> file models/truck_detection.pt
                                  -> applies to camera "truck"
    Checkbox "Cylinder Detection" -> key "cylinder_detection"
                                  -> file models/cylinder_detection.pt
                                  -> applies to camera "conveyor"
"""
import os
import cv2


MODELS_DIR = "models"

MODEL_REGISTRY = {
    "truck_detection": {
        "file": "truck_detection.pt",
        "camera": "truck",
    },
    "cylinder_detection": {
        "file": "cylinder_detection.pt",
        "camera": "conveyor",
    },
}

_loaded_models = {}


def model_path(model_key):
    return os.path.join(MODELS_DIR, MODEL_REGISTRY[model_key]["file"])


def validate_models(model_keys):
    """Raise FileNotFoundError if any requested model file is missing."""
    missing = []
    for key in model_keys:
        if key not in MODEL_REGISTRY:
            missing.append(f"{key} (unknown model key)")
            continue
        path = model_path(key)
        if not os.path.exists(path):
            missing.append(path)
    if missing:
        raise FileNotFoundError(
            "Missing model file(s): " + ", ".join(missing)
        )


def _get_model(model_key):
    if model_key in _loaded_models:
        return _loaded_models[model_key]
    from ultralytics import YOLO
    yolo = YOLO(model_path(model_key))
    _loaded_models[model_key] = yolo
    return yolo


def model_key_for_camera(camera, active_model_keys):
    for key in active_model_keys:
        if key in MODEL_REGISTRY and MODEL_REGISTRY[key]["camera"] == camera:
            return key
    return None


def detect_image(image_path, model_key=None, annotated_output_path=None):
    """
    Run detection on an image.

    Returns: list of detected class-name strings.

    If annotated_output_path is given, an annotated copy of the image
    (bounding boxes + labels drawn) is saved to that path.
    """
    if model_key is None:
        for key in MODEL_REGISTRY:
            if os.path.exists(model_path(key)):
                model_key = key
                break
        if model_key is None:
            return []

    yolo = _get_model(model_key)
    results = yolo(image_path)

    detections = []
    for result in results:
        for box in result.boxes:
            cls_id = int(box.cls[0])
            detections.append(yolo.names[cls_id])

    if annotated_output_path:
        try:
            os.makedirs(
                os.path.dirname(annotated_output_path), exist_ok=True
            )
            # Use ultralytics' built-in renderer (BGR numpy array)
            annotated = results[0].plot()
            cv2.imwrite(annotated_output_path, annotated)
        except Exception as exc:
            print(f"Failed to save annotated image: {exc}")

    return detections
