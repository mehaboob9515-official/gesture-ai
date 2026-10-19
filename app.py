
import os
import sys
import time
import webbrowser
import threading

from flask import Flask, render_template, Response, jsonify, request

import cv2
import numpy as np
import mediapipe as mp

from gesture_controller import GestureController
from gesture_recognition import recognize_gesture


# ============================================================
# PROJECT PATH
# ============================================================

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ============================================================
# OPTIONAL DESKTOP AUTOMATION
# ============================================================

pyautogui = None
MouseController = None
VolumeController = None
BrightnessController = None
DESKTOP_AUTOMATION_AVAILABLE = False

try:
    import pyautogui
    from mouse_controller import MouseController
    from volume_controller import VolumeController
    from brightness_controller import BrightnessController

    DESKTOP_AUTOMATION_AVAILABLE = True

except Exception as error:
    print("Desktop automation unavailable:", error, flush=True)


# ============================================================
# FLASK
# ============================================================

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static"
)


# ============================================================
# MEDIAPIPE
# Only the gesture worker calls hands.process().
# ============================================================

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    model_complexity=0,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.6
)


# ============================================================
# CONTROLLERS
# ============================================================

controller = GestureController(stable_time=0.35)

if DESKTOP_AUTOMATION_AVAILABLE:
    mouse = MouseController(smoothing=0.85)
    volume = VolumeController()
    brightness = BrightnessController()
else:
    mouse = None
    volume = None
    brightness = None


# ============================================================
# CAMERA AND THREAD STATE
# ============================================================

camera = None
camera_thread = None
camera_stop_event = None

processing_thread = None
processing_stop_event = None

latest_frame = None
processed_frame = None

frame_lock = threading.Lock()
camera_operation_lock = threading.Lock()


# ============================================================
# GLOBAL VARIABLES
# ============================================================

current_gesture = "None"
last_action = "None"
finger_count = 0

program_paused = False
last_action_time = 0
action_cooldown = 0.6

camera_enabled = False


# ============================================================
# COUNT FINGERS
# ============================================================

def count_fingers(landmarks):
    count = 0

    if landmarks[4].x < landmarks[3].x:
        count += 1

    if landmarks[8].y < landmarks[6].y:
        count += 1

    if landmarks[12].y < landmarks[10].y:
        count += 1

    if landmarks[16].y < landmarks[14].y:
        count += 1

    if landmarks[20].y < landmarks[18].y:
        count += 1

    return count


# ============================================================
# OPTIONAL LOCAL CAMERA CAPTURE
# Browser camera uploads use /camera_frame instead.
# ============================================================

def camera_capture():
    global latest_frame

    while (
        camera_stop_event is not None
        and not camera_stop_event.is_set()
    ):
        if camera is None:
            time.sleep(0.01)
            continue

        try:
            success, frame = camera.read()
        except cv2.error as error:
            print("Camera read error:", error, flush=True)
            time.sleep(0.05)
            continue

        if not success or frame is None:
            time.sleep(0.01)
            continue

        with frame_lock:
            latest_frame = frame

        time.sleep(0.005)


# ============================================================
# ACTIVATE CHROME ON A LOCAL WINDOWS COMPUTER
# ============================================================

def activate_chrome():
    try:
        import ctypes

        user32 = ctypes.windll.user32

        def callback(hwnd, extra):
            try:
                if not user32.IsWindowVisible(hwnd):
                    return True

                length = user32.GetWindowTextLengthW(hwnd)

                if length == 0:
                    return True

                title = ctypes.create_unicode_buffer(length + 1)

                user32.GetWindowTextW(
                    hwnd,
                    title,
                    length + 1
                )

                if "Chrome" in title.value:
                    user32.SetForegroundWindow(hwnd)
                    return False

            except Exception:
                pass

            return True

        callback_function = ctypes.WINFUNCTYPE(
            ctypes.c_bool,
            ctypes.c_void_p,
            ctypes.c_void_p
        )(callback)

        user32.EnumWindows(callback_function, 0)

    except Exception:
        pass


# ============================================================
# PERFORM GESTURE ACTION
# ============================================================

def perform_action(gesture):
    global last_action
    global last_action_time
    global program_paused

    current_time = time.time()

    if current_time - last_action_time < action_cooldown:
        return

    # Pause and resume update the application state on Render too.
    if gesture == "PAUSE":
        program_paused = True
        last_action = "PAUSED"
        last_action_time = current_time
        print(last_action, flush=True)
        return

    if gesture == "RESUME":
        program_paused = False
        last_action = "RESUMED"
        last_action_time = current_time
        print(last_action, flush=True)
        return

    # Render cannot control a visitor's physical computer.
    if not DESKTOP_AUTOMATION_AVAILABLE:
        last_action = (
            f"{gesture} "
            "(desktop action unavailable on cloud)"
        )
        print(last_action, flush=True)
        return

    try:
        if gesture == "LEFT CLICK":
            mouse.left_click()
            last_action = "LEFT CLICK"

        elif gesture == "RIGHT CLICK":
            mouse.right_click()
            last_action = "RIGHT CLICK"

        elif gesture == "VOLUME UP":
            volume.increase_volume()
            last_action = "VOLUME UP"

        elif gesture == "VOLUME DOWN":
            volume.decrease_volume()
            last_action = "VOLUME DOWN"

        elif gesture == "BRIGHTNESS UP":
            brightness.increase_brightness()
            last_action = "BRIGHTNESS UP"

        elif gesture == "BRIGHTNESS DOWN":
            brightness.decrease_brightness()
            last_action = "BRIGHTNESS DOWN"

        elif gesture == "OPEN CHROME":
            webbrowser.open("https://www.google.com")
            last_action = "OPEN CHROME"

        elif gesture == "PLAY / PAUSE MUSIC":
            pyautogui.press("playpause")
            last_action = "PLAY / PAUSE MUSIC"

        elif gesture == "SCREENSHOT":
            screenshot = pyautogui.screenshot()
            screenshot.save("gesture_screenshot.png")
            last_action = "SCREENSHOT"

        elif gesture == "NEXT TAB":
            activate_chrome()
            pyautogui.hotkey("ctrl", "tab")
            last_action = "NEXT TAB"

        elif gesture == "PREVIOUS TAB":
            activate_chrome()
            pyautogui.hotkey("ctrl", "shift", "tab")
            last_action = "PREVIOUS TAB"

        else:
            return

        last_action_time = current_time
        print("ACTION:", last_action, flush=True)

    except Exception as error:
        print("Action error:", error, flush=True)


# ============================================================
# GESTURE PROCESSING WORKER
# This is the only function that processes frames with MediaPipe.
# ============================================================

def gesture_processing_worker():
    global camera_enabled
    global current_gesture
    global finger_count
    global latest_frame
    global processed_frame

    print("GESTURE WORKER: started", flush=True)

    while (
        camera_enabled
        and processing_stop_event is not None
        and not processing_stop_event.is_set()
    ):
        try:
            with frame_lock:
                frame = (
                    latest_frame.copy()
                    if latest_frame is not None
                    else None
                )

            if frame is None:
                print(
                    "WORKER DEBUG: waiting for camera frame",
                    flush=True
                )
                time.sleep(0.01)
                continue

            print(
                "WORKER DEBUG: camera frame received",
                flush=True
            )

            # Mirror the browser camera image.
            frame = cv2.flip(frame, 1)

            rgb_frame = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            results = hands.process(rgb_frame)

            hand_detected = bool(results.multi_hand_landmarks)

            print(
                "PYTHON HAND DETECTED:",
                hand_detected,
                flush=True
            )

            current_gesture = "None"
            finger_count = 0

            status_text = (
                "PAUSED"
                if program_paused
                else "ACTIVE"
            )

            if hand_detected:
                hand_landmarks = results.multi_hand_landmarks[0]
                landmarks = hand_landmarks.landmark

                finger_count = count_fingers(landmarks)

                fingers = [
                    int(landmarks[4].x < landmarks[3].x),
                    int(landmarks[8].y < landmarks[6].y),
                    int(landmarks[12].y < landmarks[10].y),
                    int(landmarks[16].y < landmarks[14].y),
                    int(landmarks[20].y < landmarks[18].y),
                ]

                detected_gesture = recognize_gesture(
                    fingers,
                    hand_landmarks
                )

                current_gesture = detected_gesture

                print(
                    "GESTURE DEBUG:",
                    detected_gesture,
                    "| Fingers:",
                    fingers,
                    flush=True
                )

                mp_drawing.draw_landmarks(
                    frame,
                    hand_landmarks,
                    mp_hands.HAND_CONNECTIONS
                )

                # Cursor control is available only on a compatible
                # local computer, not on Render.
                if (
                    DESKTOP_AUTOMATION_AVAILABLE
                    and detected_gesture == "CURSOR CONTROL"
                    and not program_paused
                    and mouse is not None
                ):
                    try:
                        mouse.move_cursor(hand_landmarks)
                        last_action = "CURSOR CONTROL"
                    except Exception as error:
                        print("Mouse error:", error, flush=True)

                # Process stable gestures.
                if controller is not None:
                    if not program_paused:
                        if controller.update(detected_gesture):
                            perform_action(detected_gesture)

                    elif detected_gesture == "RESUME":
                        if controller.update(detected_gesture):
                            perform_action("RESUME")

            # Add status information to the processed frame.
            status_text = (
                "PAUSED"
                if program_paused
                else "ACTIVE"
            )

            cv2.putText(
                frame,
                "GESTURE AI",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 229, 255),
                2
            )

            cv2.putText(
                frame,
                f"Gesture: {current_gesture}",
                (20, 75),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                f"Fingers: {finger_count}",
                (20, 105),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                f"Status: {status_text}",
                (20, 135),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 229, 255),
                2
            )

            if hand_detected:
                cv2.putText(
                    frame,
                    "Hand: DETECTED",
                    (20, 165),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 229, 255),
                    2
                )
            else:
                cv2.putText(
                    frame,
                    "Hand: NOT DETECTED",
                    (20, 165),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )

            success, buffer = cv2.imencode(
                ".jpg",
                frame,
                [cv2.IMWRITE_JPEG_QUALITY, 65]
            )

            if success:
                with frame_lock:
                    processed_frame = buffer.tobytes()

            time.sleep(0.035)

        except Exception as error:
            print(
                f"GESTURE WORKER ERROR: {error!r}",
                flush=True
            )
            time.sleep(0.1)

    print("GESTURE WORKER: stopped", flush=True)


# ============================================================
# CAMERA FRAME GENERATOR
# Streams processed frames without calling MediaPipe.
# ============================================================

def generate_frames():
    while camera_enabled:
        with frame_lock:
            output_bytes = processed_frame

            if output_bytes is None and latest_frame is not None:
                success, buffer = cv2.imencode(
                    ".jpg",
                    latest_frame,
                    [cv2.IMWRITE_JPEG_QUALITY, 65]
                )

                if success:
                    output_bytes = buffer.tobytes()

        if output_bytes is None:
            time.sleep(0.02)
            continue

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n"
            b"Cache-Control: no-cache, no-store, must-revalidate\r\n"
            b"Pragma: no-cache\r\n"
            b"Expires: 0\r\n\r\n"
            + output_bytes
            + b"\r\n"
        )

        time.sleep(0.035)


# ============================================================
# HOME PAGE
# ============================================================

@app.route("/")
def home():
    return render_template("home.html")


# ============================================================
# LIVE PAGE
# ============================================================

@app.route("/live")
def live():
    return render_template("index.html")


# ============================================================
# ENABLE / DISABLE BROWSER CAMERA PROCESSING
# ============================================================

@app.route("/toggle_camera", methods=["POST"])
def toggle_camera():
    global camera_enabled
    global latest_frame
    global processed_frame
    global processing_thread
    global processing_stop_event

    data = request.get_json(silent=True) or {}
    requested_enabled = data.get("enabled")

    if not isinstance(requested_enabled, bool):
        return jsonify({
            "success": False,
            "error": "Please specify enabled as true or false"
        }), 400

    with camera_operation_lock:
        if requested_enabled == camera_enabled:
            return jsonify({
                "success": True,
                "enabled": camera_enabled
            })

        if requested_enabled:
            with frame_lock:
                latest_frame = None
                processed_frame = None

            processing_stop_event = threading.Event()
            camera_enabled = True

            processing_thread = threading.Thread(
                target=gesture_processing_worker,
                daemon=True,
                name="GestureProcessingWorker"
            )
            processing_thread.start()

            print(
                "Browser camera processing enabled",
                flush=True
            )

            return jsonify({
                "success": True,
                "enabled": True
            })

        camera_enabled = False

        if processing_stop_event is not None:
            processing_stop_event.set()

        thread_to_stop = processing_thread
        processing_thread = None

        if thread_to_stop is not None:
            thread_to_stop.join(timeout=2)

        with frame_lock:
            latest_frame = None
            processed_frame = None

        print(
            "Browser camera processing disabled",
            flush=True
        )

        return jsonify({
            "success": True,
            "enabled": False
        })


# ============================================================
# RECEIVE CAMERA FRAMES FROM THE BROWSER
# ============================================================

@app.route("/camera_frame", methods=["POST"])
def camera_frame():
    global latest_frame

    if not camera_enabled:
        return jsonify({
            "success": False,
            "error": "Camera is disabled"
        }), 409

    image_bytes = request.get_data(cache=False)

    if not image_bytes:
        return jsonify({
            "success": False,
            "error": "Empty camera frame"
        }), 400

    image_array = np.frombuffer(
        image_bytes,
        dtype=np.uint8
    )

    frame = cv2.imdecode(
        image_array,
        cv2.IMREAD_COLOR
    )

    if frame is None:
        return jsonify({
            "success": False,
            "error": "Invalid camera frame"
        }), 400

    with frame_lock:
        latest_frame = frame

    return jsonify({
        "success": True
    })


# ============================================================
# VIDEO FEED
# ============================================================

@app.route("/video_feed")
def video_feed():
    response = Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )

    response.headers["Cache-Control"] = (
        "no-cache, no-store, must-revalidate"
    )
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response


# ============================================================
# GESTURE DATA FOR THE FRONTEND
# ============================================================

@app.route("/gesture_data")
def gesture_data():
    status = "PAUSED" if program_paused else "ACTIVE"

    return jsonify({
        "status": status,
        "gesture": current_gesture,
        "last_action": last_action,
        "finger_count": finger_count
    })


# ============================================================
# HEALTH CHECK
# ============================================================

@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "service": "Gesture AI"
    })


# ============================================================
# START APPLICATION LOCALLY OR ON RENDER
# ============================================================

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))

    print()
    print("==============================================")
    print("          GESTURE AI WEB APPLICATION")
    print("==============================================")
    print()
    print(f"Port: {port}")
    print()
    print("Press CTRL+C to stop the application.")
    print()

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False,
        threaded=True,
        use_reloader=False
    )
