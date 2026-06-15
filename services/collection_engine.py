import os
from datetime import datetime

from services.video_finder import find_videos
from services.time_filter import filter_videos
from services.image_extractor import extract_frames
from services.video_chunker import save_video_chunks


COLLECTIONS_ROOT = "outputs/collections"


def _collections_root():
    """Honor user-configured outputs path, else default."""
    try:
        from services.settings_service import load_settings
        p = load_settings().get("outputs_path", COLLECTIONS_ROOT)
        return p or COLLECTIONS_ROOT
    except Exception:
        return COLLECTIONS_ROOT


def _build_run_folder(request_data):
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    bays = request_data.get("bays") or []
    bay_tag = "-".join(b.replace(" ", "") for b in bays) or "AllBays"
    folder = os.path.join(_collections_root(), f"{stamp}_{bay_tag}")
    os.makedirs(folder, exist_ok=True)
    return folder


def run_collection(request_data, progress_callback=None):
    """
    Image mode: extract frames at FPM, optionally detect (per camera's model).
    Video mode: split videos into chunk_size-minute clips, no detection.

    If models list is non-empty (image mode only), validate_models() is
    called first - the run aborts with FileNotFoundError if any .pt is
    missing.
    """
    if not isinstance(request_data, dict):
        raise ValueError("request_data must be a dict")

    run_folder = _build_run_folder(request_data)
    collection_type = request_data.get("collection_type", "image")
    models = request_data.get("models", []) or []

    if models and collection_type == "image":
        from services.detection_service import validate_models
        validate_models(models)

    video_files = find_videos(request_data)
    filtered_videos = filter_videos(video_files, request_data)

    if progress_callback:
        progress_callback("videos_found", {
            "total_found": len(video_files),
            "after_filter": len(filtered_videos),
            "run_folder": run_folder,
            "mode": collection_type,
            "models": models
        })

    all_results = []
    total_frames = 0
    total_chunks = 0
    total_annotated = 0

    for idx, video in enumerate(filtered_videos):
        video_path = video["path"]
        bay = video["bay"]
        camera = video["camera"]
        video_stamp = os.path.splitext(os.path.basename(video_path))[0]

        # Folder name: strip space so 'Bay 4' -> 'Bay4' consistently
        target_folder = os.path.join(
            run_folder, bay.replace(" ", ""), camera
        )

        if progress_callback:
            progress_callback("video_start", {
                "index": idx + 1,
                "total": len(filtered_videos),
                "video": video_path,
                "target_folder": target_folder
            })

        if collection_type == "video":
            chunk_size = request_data.get("chunk_size", 5)
            # Use saved ROI for this camera, if any
            try:
                from services.roi_service import get_roi
                roi = get_roi(bay, camera)
            except Exception:
                roi = None
            saved_chunks = save_video_chunks(
                video_path, target_folder, chunk_size,
                filename_prefix=f"{video_stamp}_chunk",
                roi=roi
            )
            total_chunks += len(saved_chunks)
            for chunk_path in saved_chunks:
                all_results.append({
                    "bay": bay, "camera": camera,
                    "video": video_path, "chunk": chunk_path,
                    "roi_applied": roi is not None
                })
            if progress_callback:
                progress_callback("chunks_saved", {
                    "video": video_path,
                    "chunks": len(saved_chunks),
                    "target_folder": target_folder,
                    "roi_applied": roi is not None
                })
            continue

        # ----- Image mode -----
        fpm = request_data.get("fpm", 1)
        saved_paths = extract_frames(
            video_path, target_folder, fpm,
            filename_prefix=f"{video_stamp}_f"
        )
        total_frames += len(saved_paths)

        # Apply ROI crop if one is saved for this camera
        try:
            from services.roi_service import get_roi, crop_to_roi
            roi = get_roi(bay, camera)
            if roi:
                for p in saved_paths:
                    crop_to_roi(p, roi)
        except Exception as exc:
            print(f"[engine] ROI step skipped: {exc}")
            roi = None

        if progress_callback:
            progress_callback("frames_extracted", {
                "video": video_path,
                "frames": len(saved_paths),
                "target_folder": target_folder,
                "roi_applied": roi is not None
            })

        model_key_used = None
        if models:
            from services.detection_service import model_key_for_camera
            model_key_used = model_key_for_camera(camera, models)

        annotated_folder = os.path.join(target_folder, "annotated")

        for image_path in saved_paths:
            annotated_path = None
            if model_key_used:
                annotated_path = os.path.join(
                    annotated_folder, os.path.basename(image_path)
                )
                try:
                    from services.detection_service import detect_image
                    detections = detect_image(
                        image_path,
                        model_key=model_key_used,
                        annotated_output_path=annotated_path
                    )
                    if annotated_path and os.path.exists(annotated_path):
                        total_annotated += 1
                    else:
                        annotated_path = None
                except Exception as exc:
                    print(f"[engine] Detection failed for "
                          f"{image_path}: {exc}")
                    detections = []
                    annotated_path = None
            else:
                detections = []

            all_results.append({
                "bay": bay,
                "camera": camera,
                "video": video_path,
                "image": image_path,
                "annotated": annotated_path,
                "model_used": model_key_used,
                "detections": detections
            })

        if progress_callback:
            progress_callback("detection_done", {
                "video": video_path,
                "running_total": len(all_results),
                "model_used": model_key_used
            })

    if progress_callback:
        progress_callback("finished", {
            "videos_processed": len(filtered_videos),
            "frames_extracted": total_frames,
            "chunks_saved": total_chunks,
            "annotated_saved": total_annotated,
            "detections": sum(
                len(r.get("detections", [])) for r in all_results
            ),
            "run_folder": run_folder,
            "mode": collection_type
        })

    return {
        "run_folder": run_folder,
        "results": all_results,
        "frames_extracted": total_frames,
        "chunks_saved": total_chunks,
        "annotated_saved": total_annotated,
        "videos_processed": len(filtered_videos),
        "mode": collection_type
    }
