import sys
import os
import time
import webbrowser
import threading

from flask import Flask, render_template, Response, jsonify, request

import cv2
import numpy as np
import mediapipe as mp


# Gesture recognition controller works on Render too
from gesture_controller import GestureController

# Desktop automation may be unavailable on cloud hosting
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
    print("Desktop automation unavailable:", error)

# ============================================================
# PROJECT PATH
# ============================================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ============================================================
# EXISTING PROJECT FILES
# DO NOT MODIFY THESE FILES
# ============================================================

from gesture_recognition import recognize_gesture


# ============================================================
# FLASK
# ============================================================

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static"
)


# ============================================================
# MEDIAPIPE HANDS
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
# CAMERA
# ============================================================

camera = None
camera_thread = None
camera_stop_event = None
processing_thread = None
processing_stop_event = None

latest_frame = None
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
# CAMERA CAPTURE THREAD
# ============================================================

def camera_capture():

    global latest_frame
    global camera

    while camera_stop_event is not None and not camera_stop_event.is_set():

        if camera is None:
            time.sleep(0.01)
            continue

        try:
            success, frame = camera.read()
        except cv2.error as error:
            print("Camera read error:", error)
            time.sleep(0.05)
            continue

        if not success or frame is None:
            time.sleep(0.01)
            continue

        # ----------------------------------------------------
        # STORE ONLY THE NEWEST FRAME
        # ----------------------------------------------------

        with frame_lock:
            latest_frame = frame

        time.sleep(0.005)




def gesture_processing_worker():
    global camera_enabled
    global current_gesture
    global finger_count
    global last_action
    global latest_frame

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
                print("WORKER DEBUG: waiting for camera frame", flush=True)
                time.sleep(0.01)
                continue

print("WORKER DEBUG: camera frame received", flush=True)

            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            results = hands.process(rgb_frame)

            print(
                "PYTHON HAND DETECTED:",
                bool(results.multi_hand_landmarks),
                flush=True
            )

            current_gesture = "None"
            finger_count = 0

            if results.multi_hand_landmarks:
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

                if not program_paused and controller is not None:
                    if controller.update(detected_gesture):
                        perform_action(detected_gesture)

                elif detected_gesture == "RESUME" and controller is not None:
                    if controller.update(detected_gesture):
                        perform_action("RESUME")

            time.sleep(0.035)

        except Exception as error:
            print(
                f"GESTURE WORKER ERROR: {error!r}",
                flush=True
            )
            time.sleep(0.1)

    print("GESTURE WORKER: stopped", flush=True)

# ============================================================
# COUNT FINGERS
# ============================================================

def count_fingers(landmarks):

    count = 0

    # Thumb
    if landmarks[4].x < landmarks[3].x:
        count += 1

    # Index finger
    if landmarks[8].y < landmarks[6].y:
        count += 1

    # Middle finger
    if landmarks[12].y < landmarks[10].y:
        count += 1

    # Ring finger
    if landmarks[16].y < landmarks[14].y:
        count += 1

    # Little finger
    if landmarks[20].y < landmarks[18].y:
        count += 1

    return count


# ============================================================
# ACTIVATE CHROME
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

                title = ctypes.create_unicode_buffer(
                    length + 1
                )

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

        user32.EnumWindows(
            callback_function,
            0
        )

    except Exception:
        pass


# ============================================================
# PERFORM ACTION
# ============================================================

def perform_action(gesture):

    global last_action
    global last_action_time
    global program_paused

    # Desktop actions cannot control a visitor's computer from Render.
    if not DESKTOP_AUTOMATION_AVAILABLE:
        last_action = f"{gesture} (desktop action unavailable on cloud)"
        print(last_action)
        return

    current_time = time.time()

    # Prevent repeated actions
    if current_time - last_action_time < action_cooldown:
        return

    try:

        # ----------------------------------------------------
        # LEFT CLICK
        # ----------------------------------------------------

        if gesture == "LEFT CLICK":
            mouse.left_click()
            last_action = "LEFT CLICK"

        # ----------------------------------------------------
        # RIGHT CLICK
        # ----------------------------------------------------

        elif gesture == "RIGHT CLICK":
            mouse.right_click()
            last_action = "RIGHT CLICK"

        # ----------------------------------------------------
        # VOLUME UP
        # ----------------------------------------------------

        elif gesture == "VOLUME UP":
            volume.increase_volume()
            last_action = "VOLUME UP"

        # ----------------------------------------------------
        # VOLUME DOWN
        # ----------------------------------------------------

        elif gesture == "VOLUME DOWN":
            volume.decrease_volume()
            last_action = "VOLUME DOWN"

        # ----------------------------------------------------
        # BRIGHTNESS UP
        # ----------------------------------------------------

        elif gesture == "BRIGHTNESS UP":
            brightness.increase_brightness()
            last_action = "BRIGHTNESS UP"

        # ----------------------------------------------------
        # BRIGHTNESS DOWN
        # ----------------------------------------------------

        elif gesture == "BRIGHTNESS DOWN":
            brightness.decrease_brightness()
            last_action = "BRIGHTNESS DOWN"

        # ----------------------------------------------------
        # OPEN CHROME
        # ----------------------------------------------------

        elif gesture == "OPEN CHROME":
            webbrowser.open(
                "https://www.google.com"
            )
            last_action = "OPEN CHROME"

        # ----------------------------------------------------
        # PLAY / PAUSE MUSIC
        # ----------------------------------------------------

        elif gesture == "PLAY / PAUSE MUSIC":
            pyautogui.press(
                "playpause"
            )
            last_action = "PLAY / PAUSE MUSIC"

        # ----------------------------------------------------
        # SCREENSHOT
        # ----------------------------------------------------

        elif gesture == "SCREENSHOT":
            screenshot = pyautogui.screenshot()
            screenshot.save(
                "gesture_screenshot.png"
            )
            last_action = "SCREENSHOT"

        # ----------------------------------------------------
        # NEXT TAB
        # ----------------------------------------------------

        elif gesture == "NEXT TAB":
            activate_chrome()
            pyautogui.hotkey(
                "ctrl",
                "tab"
            )
            last_action = "NEXT TAB"

        # ----------------------------------------------------
        # PREVIOUS TAB
        # ----------------------------------------------------

        elif gesture == "PREVIOUS TAB":
            activate_chrome()
            pyautogui.hotkey(
                "ctrl",
                "shift",
                "tab"
            )
            last_action = "PREVIOUS TAB"

        # ----------------------------------------------------
        # PAUSE
        # ----------------------------------------------------

        elif gesture == "PAUSE":
            program_paused = True
            last_action = "PAUSED"

        # ----------------------------------------------------
        # RESUME
        # ----------------------------------------------------

        elif gesture == "RESUME":
            program_paused = False
            last_action = "RESUMED"

        else:
            return

        last_action_time = current_time

    except Exception as error:
        print(
            "Action error:",
            error
        )


# ============================================================
# CAMERA FRAME GENERATOR
# ============================================================

def generate_frames():

    global current_gesture
    global last_action
    global finger_count

    while True:

        if not camera_enabled:
            break

        # ----------------------------------------------------
        # GET ONLY THE NEWEST CAMERA FRAME
        # ----------------------------------------------------

        with frame_lock:

            if latest_frame is None:
                frame = None
            else:
                frame = latest_frame.copy()

        if frame is None:
            time.sleep(0.01)
            continue

        # ----------------------------------------------------
        # MIRROR CAMERA
        # ----------------------------------------------------

        frame = cv2.flip(
            frame,
            1
        )

        # ----------------------------------------------------
        # CONVERT CAMERA TO RGB
        # ----------------------------------------------------

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        # ----------------------------------------------------
        # MEDIAPIPE
        # ----------------------------------------------------

        results = hands.process(
            rgb_frame
        )
        print("PYTHON HAND DETECTED:", bool(results.multi_hand_landmarks), flush=True)

        # ----------------------------------------------------
        # DEFAULT STATE
        # ----------------------------------------------------

        current_gesture = "None"
        finger_count = 0

        # ====================================================
        # HAND DETECTED
        # ====================================================

        if results.multi_hand_landmarks:

            hand_landmarks = (
                results.multi_hand_landmarks[0]
            )

            landmarks = (
                hand_landmarks.landmark
            )

            # ------------------------------------------------
            # COUNT FINGERS
            # ------------------------------------------------

            finger_count = count_fingers(
                landmarks
            )

            # ------------------------------------------------
            # DETECT FINGER STATES
            # ------------------------------------------------

            fingers = [
                1 if landmarks[4].x < landmarks[3].x else 0,
                1 if landmarks[8].y < landmarks[6].y else 0,
                1 if landmarks[12].y < landmarks[10].y else 0,
                1 if landmarks[16].y < landmarks[14].y else 0,
                1 if landmarks[20].y < landmarks[18].y else 0
            ]

            # ------------------------------------------------
            # RECOGNIZE GESTURE
            # ------------------------------------------------

            detected_gesture = recognize_gesture(
                fingers,
                hand_landmarks
            )

            current_gesture = detected_gesture

            print(
                "GESTURE DEBUG:",
                 detected_gesture,
                 "| Fingers:",
                 fingers
            )

            # ------------------------------------------------
            # DRAW HAND LANDMARKS
            # ------------------------------------------------

            mp_drawing.draw_landmarks(
                frame,
                hand_landmarks,
                mp_hands.HAND_CONNECTIONS
            )

            # =================================================
            # CURSOR CONTROL
            # =================================================

            if (
                DESKTOP_AUTOMATION_AVAILABLE
                and detected_gesture == "CURSOR CONTROL"
                and not program_paused
            ):

                try:
                    mouse.move_cursor(
                        hand_landmarks
                    )
                    last_action = "CURSOR CONTROL"

                except Exception as error:
                    print(
                        "Mouse error:",
                        error
                    )

            # =================================================
            # NORMAL GESTURE ACTIONS
            # =================================================

            if not program_paused and controller is not None:

                action_ready = controller.update(
                    detected_gesture
                )

                if action_ready:
                    perform_action(
                        detected_gesture
                    )

            # =================================================
            # RESUME WHEN PAUSED
            # =================================================

            elif detected_gesture == "RESUME" and controller is not None:

                action_ready = controller.update(
                    detected_gesture
                )

                if action_ready:
                    perform_action(
                        "RESUME"
                    )

            # =================================================
            # CAMERA TEXT
            # =================================================

            status_text = (
                "PAUSED"
                if program_paused
                else "ACTIVE"
            )

            cv2.putText(
                frame,
                "GESTURE AI",
                (20, 55),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (0, 229, 255),
                2
            )

            cv2.putText(
                frame,
                f"Gesture: {detected_gesture}",
                (20, 95),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                f"Fingers: {finger_count}",
                (20, 125),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                f"Status: {status_text}",
                (20, 155),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                "Hand: DETECTED",
                (20, 185),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (0, 229, 255),
                2
            )

            if last_action != "None":

                cv2.putText(
                    frame,
                    f"Action: {last_action}",
                    (20, 215),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 229, 255),
                    2
                )

        # ====================================================
        # NO HAND
        # ====================================================

        else:
            pass

        # ====================================================
        # ENCODE CAMERA FRAME
        # ====================================================

        success, buffer = cv2.imencode(
            ".jpg",
            frame,
            [
                cv2.IMWRITE_JPEG_QUALITY,
                65
            ]
        )

        if not success:
            continue

        frame_bytes = buffer.tobytes()

        # ====================================================
        # SEND FRAME TO BROWSER
        # ====================================================

        if not camera_enabled:
            break

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n"
            b"Cache-Control: no-cache, no-store, must-revalidate\r\n"
            b"Pragma: no-cache\r\n"
            b"Expires: 0\r\n\r\n"
            + frame_bytes
            + b"\r\n"
        )

        # Limit stream to approximately 25–30 FPS
        time.sleep(0.035)


# ============================================================
# HOME PAGE
# ============================================================

@app.route("/")
def home():
    return render_template("home.html")


@app.route("/live")
def live():
    return render_template("index.html")


@app.route("/toggle_camera", methods=["POST"])
def toggle_camera():

    global camera_enabled
    global latest_frame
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

        # Do not toggle if the camera is already in the requested state.
        if requested_enabled == camera_enabled:
            return jsonify({
                "success": True,
                "enabled": camera_enabled
            })

        if requested_enabled:

            with frame_lock:
                latest_frame = None

            processing_stop_event = threading.Event()
            camera_enabled = True

            processing_thread = threading.Thread(
                target=gesture_processing_worker,
                daemon=True
            )
            processing_thread.start()

            print("Browser camera processing enabled")

            return jsonify({
                "success": True,
                "enabled": True
            })

        # Disable camera processing.
        camera_enabled = False

        if processing_stop_event is not None:
            processing_stop_event.set()

        thread_to_stop = processing_thread
        processing_thread = None

        if thread_to_stop is not None:
            thread_to_stop.join(timeout=1)

        with frame_lock:
            latest_frame = None

        print("Browser camera processing disabled")

        return jsonify({
            "success": True,
            "enabled": False
        })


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
# LIVE CAMERA
# ============================================================

@app.route("/video_feed")
def video_feed():

    response = Response(
        generate_frames(),
        mimetype=(
            "multipart/x-mixed-replace; "
            "boundary=frame"
        )
    )

    response.headers["Cache-Control"] = (
        "no-cache, no-store, must-revalidate"
    )

    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response


# ============================================================
# GESTURE DATA
# ============================================================

@app.route("/gesture_data")
def gesture_data():

    status = (
        "PAUSED"
        if program_paused
        else "ACTIVE"
    )

    return jsonify({
        "status": status,
        "gesture": current_gesture,
        "last_action": last_action,
        "finger_count": finger_count
    })


# ============================================================
# START APPLICATION
# ============================================================

if __name__ == "__main__":

    print()
    print(
        "=============================================="
    )
    print(
        "          GESTURE AI WEB APPLICATION"
    )
    print(
        "=============================================="
    )
    print()

    print(
        "Website: http://127.0.0.1:5000"
    )

    print()

    print(
        "Press CTRL+C to stop the application."
    )

    print()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        threaded=True,
        use_reloader=False
    )
