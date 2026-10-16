import time


class GestureController:

    def __init__(self, stable_time=0.3):
        self.stable_time = stable_time

        self.current_gesture = None
        self.start_time = None
        self.last_action = None

    def update(self, gesture):

        # New gesture
        if gesture != self.current_gesture:
            self.current_gesture = gesture
            self.start_time = time.time()
            self.last_action = None

        # Unknown gesture
        if gesture == "UNKNOWN":
            return False

        # Calculate how long the gesture has been held
        elapsed_time = time.time() - self.start_time

        # Gesture is stable
        if elapsed_time >= self.stable_time:

            # Allow action only once
            if self.last_action != gesture:
                self.last_action = gesture
                return True

        return False

    def is_stable(self):
        """
        Returns True while the current gesture
        has been held for the required time.
        """

        if self.current_gesture is None:
            return False

        if self.current_gesture == "UNKNOWN":
            return False

        if self.start_time is None:
            return False

        elapsed_time = time.time() - self.start_time

        return elapsed_time >= self.stable_time

    def get_current_gesture(self):
        return self.current_gesture
    