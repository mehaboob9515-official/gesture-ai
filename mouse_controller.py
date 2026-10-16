import pyautogui


class MouseController:

    def __init__(self, smoothing=0.85):

        self.screen_width, self.screen_height = pyautogui.size()

        self.smoothing = smoothing

        # Start cursor in center
        self.previous_x = self.screen_width // 2
        self.previous_y = self.screen_height // 2

        # Camera movement area
        self.margin_x = 0.10
        self.margin_y = 0.10

        # Previous camera position
        self.previous_camera_x = None
        self.previous_camera_y = None

        # Camera smoothing
        self.camera_smoothing = 0.50

        # Ignore tiny cursor movements
        self.deadzone = 5

    def move_cursor(self, hand_landmarks):

        # Index fingertip = landmark 8
        index_tip = hand_landmarks.landmark[8]

        # Raw camera coordinates
        raw_x = index_tip.x
        raw_y = index_tip.y

        # --------------------------------
        # Smooth MediaPipe camera position
        # --------------------------------

        if self.previous_camera_x is None:

            self.previous_camera_x = raw_x
            self.previous_camera_y = raw_y

        else:

            self.previous_camera_x = (
                self.previous_camera_x
                + (
                    raw_x - self.previous_camera_x
                ) * self.camera_smoothing
            )

            self.previous_camera_y = (
                self.previous_camera_y
                + (
                    raw_y - self.previous_camera_y
                ) * self.camera_smoothing
            )

        x = self.previous_camera_x
        y = self.previous_camera_y

        # --------------------------------
        # Keep inside usable camera area
        # --------------------------------

        x = max(
            self.margin_x,
            min(1 - self.margin_x, x)
        )

        y = max(
            self.margin_y,
            min(1 - self.margin_y, y)
        )

        # --------------------------------
        # Convert camera coordinates
        # --------------------------------

        x = (
            x - self.margin_x
        ) / (
            1 - 2 * self.margin_x
        )

        y = (
            y - self.margin_y
        ) / (
            1 - 2 * self.margin_y
        )

        # --------------------------------
        # Convert to screen coordinates
        # --------------------------------

        target_x = int(
            x * self.screen_width
        )

        target_y = int(
            y * self.screen_height
        )

        # --------------------------------
        # Ignore tiny movements
        # --------------------------------

        if abs(
            target_x - self.previous_x
        ) < self.deadzone:

            target_x = self.previous_x

        if abs(
            target_y - self.previous_y
        ) < self.deadzone:

            target_y = self.previous_y

        # --------------------------------
        # Smooth screen movement
        # --------------------------------

        current_x = (
            self.previous_x
            + (
                target_x - self.previous_x
            ) * self.smoothing
        )

        current_y = (
            self.previous_y
            + (
                target_y - self.previous_y
            ) * self.smoothing
        )

        # --------------------------------
        # Move cursor
        # --------------------------------

        pyautogui.moveTo(
            int(current_x),
            int(current_y),
            duration=0
        )

        # Save cursor position
        self.previous_x = current_x
        self.previous_y = current_y

    def left_click(self):

        pyautogui.click()

    def right_click(self):

        pyautogui.rightClick()