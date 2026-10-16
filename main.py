import cv2
import mediapipe as mp
import webbrowser
import pyautogui
import ctypes
import time

from gesture_recognition import recognize_gesture
from gesture_controller import GestureController
from mouse_controller import MouseController
from volume_controller import VolumeController
from brightness_controller import BrightnessController


# -----------------------------
# MediaPipe setup
# -----------------------------

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7
)

controller = GestureController(stable_time=0.35)

# Keep your preferred smoothing value
mouse = MouseController(smoothing=0.85)

volume = VolumeController()
brightness = BrightnessController()

last_action = "None"
last_action_time = 0
action_cooldown = 0.6

# Program pause/resume state
program_paused = False

# Prevent repeated action while holding the same gesture
gesture_action_used = False


# -----------------------------
# Project title
# -----------------------------

PROJECT_TITLE = "AI-BASED REAL TIME HAND GESTURE RECOGNITION SYSTEM (GESTURE AI)"


# -----------------------------
# Function to detect fingers
# -----------------------------

def count_fingers(hand_landmarks):

    landmarks = hand_landmarks.landmark

    fingers = []

    # Thumb
    if landmarks[4].x < landmarks[3].x:
        fingers.append(1)
    else:
        fingers.append(0)

    # Index finger
    if landmarks[8].y < landmarks[6].y:
        fingers.append(1)
    else:
        fingers.append(0)

    # Middle finger
    if landmarks[12].y < landmarks[10].y:
        fingers.append(1)
    else:
        fingers.append(0)

    # Ring finger
    if landmarks[16].y < landmarks[14].y:
        fingers.append(1)
    else:
        fingers.append(0)

    # Little finger
    if landmarks[20].y < landmarks[18].y:
        fingers.append(1)
    else:
        fingers.append(0)

    return fingers


# -----------------------------
# Windows keyboard functions
# -----------------------------

def find_window_by_class(class_name):

    user32 = ctypes.windll.user32

    found_hwnd = [0]

    @ctypes.WINFUNCTYPE(
        ctypes.c_bool,
        ctypes.c_void_p,
        ctypes.c_void_p
    )
    def enum_callback(hwnd, lparam):

        if not user32.IsWindowVisible(hwnd):
            return True

        class_buffer = ctypes.create_unicode_buffer(256)

        user32.GetClassNameW(
            hwnd,
            class_buffer,
            256
        )

        if class_buffer.value == class_name:
            found_hwnd[0] = hwnd
            return False

        return True

    user32.EnumWindows(
        enum_callback,
        0
    )

    return found_hwnd[0]


def activate_chrome():

    user32 = ctypes.windll.user32

    chrome_hwnd = find_window_by_class(
        "Chrome_WidgetWin_1"
    )

    if chrome_hwnd == 0:

        print("CHROME WINDOW NOT FOUND")

        return False

    print("CHROME FOUND")

    # Restore Chrome only if minimized
    if user32.IsIconic(chrome_hwnd):

        user32.ShowWindow(
            chrome_hwnd,
            9
        )

    # Bring Chrome to front
    user32.BringWindowToTop(
        chrome_hwnd
    )

    user32.SetForegroundWindow(
        chrome_hwnd
    )

    time.sleep(0.5)

    # Check active window
    active_hwnd = user32.GetForegroundWindow()

    if active_hwnd != chrome_hwnd:

        print("CHROME DID NOT GET FOCUS")

        return False

    print("CHROME HAS FOCUS")

    return True


def next_tab():

    print("NEXT TAB")

    if not activate_chrome():

        print("NEXT TAB CANCELLED")

        return

    pyautogui.hotkey(
        "ctrl",
        "tab"
    )

    print("NEXT TAB DONE")


def previous_tab():

    print("PREVIOUS TAB")

    if not activate_chrome():

        print("PREVIOUS TAB CANCELLED")

        return

    pyautogui.hotkey(
        "ctrl",
        "shift",
        "tab"
    )

    print("PREVIOUS TAB DONE")


# -----------------------------
# Open webcam
# -----------------------------

cap = cv2.VideoCapture(0)

cap.set(
    cv2.CAP_PROP_FRAME_WIDTH,
    640
)

cap.set(
    cv2.CAP_PROP_FRAME_HEIGHT,
    480
)

cap.set(
    cv2.CAP_PROP_FPS,
    30
)

if not cap.isOpened():

    print("ERROR: Could not open webcam.")

    exit()

print(PROJECT_TITLE)
print("Finger detection started!")
print("Press Q to quit.")


# -----------------------------
# Main loop
# -----------------------------

while True:

    success, frame = cap.read()

    if not success:

        print("ERROR: Could not read frame.")

        break

    # Mirror webcam
    frame = cv2.flip(
        frame,
        1
    )

    # Convert BGR -> RGB
    rgb_frame = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2RGB
    )

    # Detect hand
    results = hands.process(
        rgb_frame
    )

    # -----------------------------
    # Display project title
    # -----------------------------

    cv2.putText(
        frame,
        "GESTURE AI",
        (20, 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (0, 0, 255),
        2
    )

    # -----------------------------
    # Hand detected
    # -----------------------------

    if results.multi_hand_landmarks:

        for hand_landmarks in results.multi_hand_landmarks:

            # -----------------------------
            # Draw hand landmarks
            # -----------------------------

            mp_drawing.draw_landmarks(
                frame,
                hand_landmarks,
                mp_hands.HAND_CONNECTIONS
            )

            # -----------------------------
            # Detect fingers
            # -----------------------------

            fingers = count_fingers(
                hand_landmarks
            )

            finger_count = sum(
                fingers
            )

            # -----------------------------
            # Recognize gesture
            # -----------------------------

            gesture = recognize_gesture(
                fingers,
                hand_landmarks
            )

            # -----------------------------
            # Update gesture controller
            # -----------------------------

            action_ready = controller.update(
                gesture
            )

            current_time = time.time()

            # -----------------------------
            # Action cooldown
            # -----------------------------

            if (
                current_time - last_action_time
                < action_cooldown
            ):

                action_ready = False

            # -----------------------------
            # PAUSE
            # -----------------------------

            if (
                action_ready
                and not gesture_action_used
                and gesture == "PAUSE"
                and not program_paused
            ):

                print(
                    "PAUSE ACTION TRIGGERED"
                )

                program_paused = True

                gesture_action_used = True

                last_action = "PAUSED"
                last_action_time = current_time

            # -----------------------------
            # RESUME
            # -----------------------------

            elif (
                action_ready
                and not gesture_action_used
                and gesture == "RESUME"
                and program_paused
            ):

                print(
                    "RESUME ACTION TRIGGERED"
                )

                program_paused = False

                gesture_action_used = True

                last_action = "RESUMED"
                last_action_time = current_time

            # -----------------------------
            # Reset action lock
            # -----------------------------

            if gesture not in [
                "PAUSE",
                "RESUME"
            ]:

                gesture_action_used = False

            # -----------------------------
            # Cursor control
            # -----------------------------

            if gesture == "CURSOR CONTROL":

                if not program_paused:

                    mouse.move_cursor(
                        hand_landmarks
                    )

            # -----------------------------
            # LEFT CLICK
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "LEFT CLICK"
            ):

                print(
                    "LEFT CLICK ACTION TRIGGERED"
                )

                mouse.left_click()

                gesture_action_used = True

                last_action = "LEFT CLICK"
                last_action_time = current_time

            # -----------------------------
            # RIGHT CLICK
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "RIGHT CLICK"
            ):

                print(
                    "RIGHT CLICK ACTION TRIGGERED"
                )

                mouse.right_click()

                gesture_action_used = True

                last_action = "RIGHT CLICK"
                last_action_time = current_time

            # -----------------------------
            # VOLUME UP
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "VOLUME UP"
            ):

                print(
                    "VOLUME UP ACTION TRIGGERED"
                )

                volume.increase_volume()

                gesture_action_used = True

                last_action = "VOLUME UP"
                last_action_time = current_time

            # -----------------------------
            # VOLUME DOWN
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "VOLUME DOWN"
            ):

                print(
                    "VOLUME DOWN ACTION TRIGGERED"
                )

                volume.decrease_volume()

                gesture_action_used = True

                last_action = "VOLUME DOWN"
                last_action_time = current_time

            # -----------------------------
            # BRIGHTNESS UP
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "BRIGHTNESS UP"
            ):

                print(
                    "BRIGHTNESS UP ACTION TRIGGERED"
                )

                brightness.increase_brightness()

                gesture_action_used = True

                last_action = "BRIGHTNESS UP"
                last_action_time = current_time

            # -----------------------------
            # BRIGHTNESS DOWN
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "BRIGHTNESS DOWN"
            ):

                print(
                    "BRIGHTNESS DOWN ACTION TRIGGERED"
                )

                brightness.decrease_brightness()

                gesture_action_used = True

                last_action = "BRIGHTNESS DOWN"
                last_action_time = current_time

            # -----------------------------
            # OPEN CHROME
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "OPEN CHROME"
            ):

                print(
                    "OPEN CHROME ACTION TRIGGERED"
                )

                webbrowser.open(
                    "https://www.google.com"
                )

                gesture_action_used = True

                last_action = "OPEN CHROME"
                last_action_time = current_time

            # -----------------------------
            # PLAY / PAUSE MUSIC
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "PLAY / PAUSE MUSIC"
            ):

                print(
                    "PLAY / PAUSE MUSIC ACTION TRIGGERED"
                )

                pyautogui.press(
                    "playpause"
                )

                gesture_action_used = True

                last_action = "PLAY / PAUSE MUSIC"
                last_action_time = current_time

            # -----------------------------
            # SCREENSHOT
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "SCREENSHOT"
            ):

                print(
                    "SCREENSHOT ACTION TRIGGERED"
                )

                screenshot = pyautogui.screenshot()

                screenshot.save(
                    "gesture_screenshot.png"
                )

                gesture_action_used = True

                last_action = "SCREENSHOT"
                last_action_time = current_time

            # -----------------------------
            # NEXT TAB
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "NEXT TAB"
            ):

                print(
                    "NEXT TAB ACTION TRIGGERED"
                )

                next_tab()

                gesture_action_used = True

                last_action = "NEXT TAB"
                last_action_time = current_time

            # -----------------------------
            # PREVIOUS TAB
            # -----------------------------

            if (
                action_ready
                and not program_paused
                and not gesture_action_used
                and gesture == "PREVIOUS TAB"
            ):

                print(
                    "PREVIOUS TAB ACTION TRIGGERED"
                )

                previous_tab()

                gesture_action_used = True

                last_action = "PREVIOUS TAB"
                last_action_time = current_time

            # -----------------------------
            # ACTION CONFIRMATION
            # -----------------------------

            confirmation_duration = 0.8

            real_actions = [
                "LEFT CLICK",
                "RIGHT CLICK",
                "VOLUME UP",
                "VOLUME DOWN",
                "BRIGHTNESS UP",
                "BRIGHTNESS DOWN",
                "OPEN CHROME",
                "PLAY / PAUSE MUSIC",
                "SCREENSHOT",
                "NEXT TAB",
                "PREVIOUS TAB"
            ]

            if (
                last_action in real_actions
                and time.time() - last_action_time
                < confirmation_duration
            ):

                cv2.putText(
                    frame,
                    f"ACTION: {last_action}",
                    (20, 340),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 0, 255),
                    2
                )

            # -----------------------------
            # Display finger count
            # -----------------------------

            cv2.putText(
                frame,
                f"Fingers: {finger_count}",
                (20, 60),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2
            )

            # -----------------------------
            # Display current gesture
            # -----------------------------

            cv2.putText(
                frame,
                f"Gesture: {gesture}",
                (20, 300),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2
            )

            # -----------------------------
            # Display last action
            # -----------------------------

            cv2.putText(
                frame,
                f"Last Action: {last_action}",
                (20, 380),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 0, 255),
                2
            )

            # -----------------------------
            # Display program status
            # -----------------------------

            status_text = (
                "PAUSED"
                if program_paused
                else "ACTIVE"
            )

            cv2.putText(
                frame,
                f"Status: {status_text}",
                (20, 410),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 0, 255),
                2
            )

            # -----------------------------
            # Display quit instruction
            # -----------------------------

            cv2.putText(
                frame,
                "Q = Quit",
                (20, 440),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 0, 255),
                2
            )

    # -----------------------------
    # Reset action lock when hand disappears
    # -----------------------------

    if not results.multi_hand_landmarks:

        gesture_action_used = False

    # -----------------------------
    # Show webcam
    # -----------------------------

    cv2.imshow(
        "AI-Based Real Time Hand Gesture Recognition System (Gesture AI)",
        frame
    )

    cv2.setWindowProperty(
        "AI-Based Real Time Hand Gesture Recognition System (Gesture AI)",
        cv2.WND_PROP_TOPMOST,
        1
    )

    # -----------------------------
    # Quit with Q
    # -----------------------------

    if cv2.waitKey(1) & 0xFF == ord("q"):

        break


# -----------------------------
# Cleanup
# -----------------------------

cap.release()
hands.close()
cv2.destroyAllWindows()