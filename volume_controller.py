from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL


class VolumeController:

    def __init__(self):
        devices = AudioUtilities.GetSpeakers()

        # Newer pycaw versions provide the endpoint through the device interface
        interface = devices._dev.Activate(
            IAudioEndpointVolume._iid_,
            CLSCTX_ALL,
            None
        )

        self.volume = cast(
            interface,
            POINTER(IAudioEndpointVolume)
        )

    def increase_volume(self, amount=0.05):
        current = self.volume.GetMasterVolumeLevelScalar()

        new_volume = min(1.0, current + amount)

        self.volume.SetMasterVolumeLevelScalar(
            new_volume,
            None
        )

    def decrease_volume(self, amount=0.05):
        current = self.volume.GetMasterVolumeLevelScalar()

        new_volume = max(0.0, current - amount)

        self.volume.SetMasterVolumeLevelScalar(
            new_volume,
            None
        )