import screen_brightness_control as sbc


class BrightnessController:

    def __init__(self):
        self.step = 10

    def increase_brightness(self):
        current = sbc.get_brightness()[0]
        new_brightness = min(100, current + self.step)

        sbc.set_brightness(new_brightness)

    def decrease_brightness(self):
        current = sbc.get_brightness()[0]
        new_brightness = max(0, current - self.step)

        sbc.set_brightness(new_brightness)