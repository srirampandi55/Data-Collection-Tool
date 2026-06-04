import cv2

def test_rtsp(rtsp_url):

    print("Trying:", rtsp_url)

    cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)

    if not cap.isOpened():
        print("Connection Failed")
        return

    ret, frame = cap.read()

    if ret:
        print("Connected Successfully")
        print("Frame Shape:", frame.shape)
    else:
        print("Connected but unable to read frame")

    cap.release()