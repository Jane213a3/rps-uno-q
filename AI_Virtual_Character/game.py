
import cv2
import mediapipe as mp
import os
import time
import threading
import atexit

from flask import Flask, Response, jsonify, request, send_from_directory

# =====================================
# 1. Flask 設定
# =====================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "hand_landmarker.task")

app = Flask(
    __name__,
    static_folder=BASE_DIR,
    static_url_path=""
)

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(
        f"Cannot find model: {MODEL_PATH}"
    )

# =====================================
# 2. MediaPipe 設定
# =====================================

BaseOptions = mp.tasks.BaseOptions
HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode

# 路徑含中文（OneDrive 桌面）時，MediaPipe 直接用路徑會打不開，
# 所以先用 Python 把模型讀進記憶體再交給它
with open(MODEL_PATH, "rb") as model_file:
    MODEL_BUFFER = model_file.read()

options = HandLandmarkerOptions(
    base_options=BaseOptions(
        model_asset_buffer=MODEL_BUFFER
    ),
    running_mode=RunningMode.VIDEO,
    num_hands=1,
    min_hand_detection_confidence=0.5,
    min_hand_presence_confidence=0.5,
    min_tracking_confidence=0.5
)

# =====================================
# 3. 共用資料
# =====================================

latest_gesture = "NO HAND"
latest_frame = None

data_lock = threading.Lock()
camera_running = True

# =====================================
# 4. 手勢辨識
# =====================================

def recognize_gesture(landmarks):

    fingers = [
        (8, 6),
        (12, 10),
        (16, 14),
        (20, 18)
    ]

    extended = []

    for tip, pip in fingers:

        if landmarks[tip].y < landmarks[pip].y - 0.02:
            extended.append(True)
        else:
            extended.append(False)

    if extended == [False, False, False, False]:
        return "ROCK"

    elif extended == [True, True, True, True]:
        return "PAPER"

    elif extended == [True, True, False, False]:
        return "SCISSORS"

    return "UNKNOWN"


# =====================================
# 5. 攝影機與 AI 辨識背景執行緒
# =====================================

def camera_worker():

    global latest_gesture
    global latest_frame
    global camera_running

    cap = cv2.VideoCapture(0)

    if not cap.isOpened():

        print("Cannot open camera!")

        with data_lock:
            latest_gesture = "ERROR"

        return

    print("Camera connected successfully!")

    try:

        with HandLandmarker.create_from_options(options) as detector:

            print("MediaPipe detector ready!")

            detection_error_reported = False

            while camera_running:

                # -------------------------
                # 讀取攝影機畫面
                # -------------------------

                ret, frame = cap.read()

                if not ret:
                    time.sleep(0.05)
                    continue

                frame = cv2.flip(frame, 1)



                # -------------------------
                # MediaPipe 手勢辨識
                # -------------------------

                gesture = "NO HAND"

                try:

                    rgb = cv2.cvtColor(
                        frame,
                        cv2.COLOR_BGR2RGB
                    )

                    mp_image = mp.Image(
                        image_format=mp.ImageFormat.SRGB,
                        data=rgb
                    )

                    timestamp = int(
                        time.monotonic() * 1000
                    )

                    detection = detector.detect_for_video(
                        mp_image,
                        timestamp
                    )

                    if detection.hand_landmarks:

                        landmarks = detection.hand_landmarks[0]

                        gesture = recognize_gesture(landmarks)

                        height, width, _ = frame.shape

                        for point in landmarks:

                            x = int(point.x * width)
                            y = int(point.y * height)

                            cv2.circle(
                                frame,
                                (x, y),
                                5,
                                (0, 255, 0),
                                -1
                            )

                    detection_error_reported = False

                except Exception as error:

                    gesture = "ERROR"

                    if not detection_error_reported:

                        print(
                            "MediaPipe detection error:",
                            error
                        )

                        detection_error_reported = True

                # -------------------------
                # 更新手勢資料
                # -------------------------

                with data_lock:
                    latest_gesture = gesture

                # -------------------------
                # 加上畫面文字
                # -------------------------

                cv2.putText(
                    frame,
                    "AI ROCK PAPER SCISSORS",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (255, 255, 255),
                    2
                )

                cv2.putText(
                    frame,
                    "GESTURE: " + gesture,
                    (15, 65),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 255, 255),
                    2
                )

                # -------------------------
                # 更新辨識後的攝影機畫面
                # -------------------------

                success, encoded = cv2.imencode(
                    ".jpg",
                    frame,
                    [cv2.IMWRITE_JPEG_QUALITY, 85]
                )

                if success:

                    with data_lock:
                        latest_frame = encoded.tobytes()

    except Exception as error:

        print("Camera worker error:", error)

        with data_lock:
            latest_gesture = "ERROR"

    finally:

        cap.release()

        print("Camera released!")


# =====================================
# 6. 網頁首頁
# =====================================

@app.route("/")
def index():

    return send_from_directory(
        BASE_DIR,
        "index.html"
    )


# =====================================
# 7. 傳送手勢資料
# =====================================

@app.route("/gesture")
def get_gesture():

    with data_lock:
        gesture = latest_gesture

    return jsonify({
        "gesture": gesture
    })


# =====================================
# 7.5 回合結果（給 UNO Q 取用）
# =====================================

last_round = {
    "id": 0,
    "player": None,
    "ai": None,
    "outcome": None
}


@app.route("/round_result", methods=["POST"])
def round_result():

    data = request.get_json(silent=True) or {}

    with data_lock:
        last_round["id"] += 1
        last_round["player"] = data.get("player")
        last_round["ai"] = data.get("ai")
        last_round["outcome"] = data.get("outcome")

    return jsonify({"ok": True})


@app.route("/last_round")
def get_last_round():

    with data_lock:
        return jsonify(last_round)


# =====================================
# 7.6 給 UNO Q 的事件（倒數開始 / 結果 / 回到待機）
# =====================================

board_event = {
    "id": 0,
    "type": None,      # "start" | "result" | "idle"
    "outcome": None    # "win" | "lose" | "draw"（玩家的結果）
}


@app.route("/board_event", methods=["POST"])
def post_board_event():

    data = request.get_json(silent=True) or {}

    with data_lock:
        board_event["id"] += 1
        board_event["type"] = data.get("type")
        board_event["outcome"] = data.get("outcome")

    return jsonify({"ok": True})


@app.route("/last_event")
def get_last_event():

    with data_lock:
        return jsonify(board_event)


# =====================================
# 8. 產生攝影機影像串流
# =====================================

def generate_frames():

    while camera_running:

        with data_lock:
            frame = latest_frame

        if frame is None:

            time.sleep(0.05)
            continue

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + frame
            + b"\r\n"
        )

        time.sleep(0.03)


# =====================================
# 9. 攝影機串流網址
# =====================================

@app.route("/video_feed")
def video_feed():

    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache"
        }
    )


# =====================================
# 10. 關閉攝影機
# =====================================

def shutdown_camera():

    global camera_running

    camera_running = False


atexit.register(shutdown_camera)


# =====================================
# 11. 啟動伺服器
# =====================================

if __name__ == "__main__":

    print("================================")
    print("AI ROCK PAPER SCISSORS SERVER")
    print("================================")

    camera_thread = threading.Thread(
        target=camera_worker,
        daemon=True
    )

    camera_thread.start()

    print("Open browser: http://127.0.0.1:5000")

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        threaded=True,
        use_reloader=False
    )
