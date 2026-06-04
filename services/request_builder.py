def build_request(main_window):
    """
    Pack the MainWindow's selections into the dict the engine consumes.
    Always returns ints for fpm/chunk_size (the GUI already validated them).
    """
    request_data = {
        "collection_type": main_window.collection_type,
        "bays": main_window.selected_bays,
        "cameras": main_window.selected_cameras,
        "date": main_window.selected_date,
        "start_time": main_window.selected_start_time,
        "end_time": main_window.selected_end_time,
        "models": []
    }

    if main_window.truck_model_var.get():
        request_data["models"].append("truck_detection")
    if main_window.cylinder_model_var.get():
        request_data["models"].append("cylinder_detection")

    if main_window.collection_type == "image":
        try:
            request_data["fpm"] = int(main_window.selected_fpm)
        except (TypeError, ValueError):
            request_data["fpm"] = 1
    else:
        try:
            request_data["chunk_size"] = int(main_window.selected_chunk)
        except (TypeError, ValueError):
            request_data["chunk_size"] = 5

    return request_data
