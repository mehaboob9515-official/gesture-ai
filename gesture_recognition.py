import math


def calculate_distance(point1, point2):
    """
    Calculate the distance between two hand landmarks.
    """
    return math.sqrt(
        (point1.x - point2.x) ** 2 +
        (point1.y - point2.y) ** 2
    )


def recognize_gesture(fingers, hand_landmarks=None):
    """
    Recognize hand gestures.

    fingers:
    [thumb, index, middle, ring, little]

    1 = finger up
    0 = finger down
    """

    thumb, index, middle, ring, little = fingers

    # --------------------------------
    # PINCH → LEFT CLICK
    # --------------------------------

    if hand_landmarks is not None:

        landmarks = hand_landmarks.landmark

        thumb_tip = landmarks[4]
        index_tip = landmarks[8]

        distance = calculate_distance(
            thumb_tip,
            index_tip
        )

        if distance < 0.06:
            return "LEFT CLICK"

    # --------------------------------
    # FIST → RESUME
    # --------------------------------

    if fingers == [0, 0, 0, 0, 0]:
        return "RESUME"

    # --------------------------------
    # OPEN PALM → PAUSE
    # --------------------------------

    if fingers == [1, 1, 1, 1, 1]:
        return "PAUSE"

    # --------------------------------
    # BRIGHTNESS UP
    # Thumb + Index + Middle
    # --------------------------------

    if fingers == [1, 1, 1, 0, 0]:
        return "BRIGHTNESS UP"

    # --------------------------------
    # BRIGHTNESS DOWN
    # Thumb + Index UP
    # Middle DOWN
    # --------------------------------

    if fingers == [1, 1, 0, 0, 0]:
        return "BRIGHTNESS DOWN"

    # --------------------------------
    # INDEX → CURSOR CONTROL
    # --------------------------------

    if fingers == [0, 1, 0, 0, 0]:
        return "CURSOR CONTROL"

    # --------------------------------
    # INDEX + MIDDLE → RIGHT CLICK
    # --------------------------------

    if fingers == [0, 1, 1, 0, 0]:
        return "RIGHT CLICK"

    # --------------------------------
    # NEXT TAB
    # Index + Middle + Ring UP
    # Thumb + Little DOWN
    # --------------------------------

    if fingers == [0, 1, 1, 1, 0]:
        return "NEXT TAB"

    # --------------------------------
    # PREVIOUS TAB
    # Middle + Ring UP
    # Thumb + Index + Little DOWN
    # --------------------------------

    if fingers == [0, 0, 1, 1, 0]:
        return "PREVIOUS TAB"

    # --------------------------------
    # THUMB UP / DOWN → VOLUME
    # --------------------------------

    if index == 0 and middle == 0 and ring == 0 and little == 0:

        if hand_landmarks is not None:

            landmarks = hand_landmarks.landmark

            thumb_tip = landmarks[4]
            thumb_ip = landmarks[3]

            # 👍 VOLUME UP
            if thumb_tip.y < thumb_ip.y:
                return "VOLUME UP"

            # 👎 VOLUME DOWN
            if thumb_tip.y > thumb_ip.y:
                return "VOLUME DOWN"

    # --------------------------------
    # THUMB + LITTLE → OPEN CHROME
    # --------------------------------

    if fingers == [1, 0, 0, 0, 1]:
        return "OPEN CHROME"

    # --------------------------------
    # THUMB + INDEX + LITTLE → PLAY/PAUSE
    # --------------------------------

    if fingers == [1, 1, 0, 0, 1]:
        return "PLAY / PAUSE MUSIC"

    # --------------------------------
    # FOUR FINGERS → SCREENSHOT
    # --------------------------------

    if fingers == [0, 1, 1, 1, 1]:
        return "SCREENSHOT"

    return "UNKNOWN"