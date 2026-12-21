"""CardputerZero rpicam adapter for the upstream image entropy views."""
from PIL import Image
from probe.device import camera, read_yuv420
from seedsigner.controller import active


class CameraConnectionError(OSError):
    pass


class Camera:
    @classmethod
    def get_instance(cls):
        host = active.get()
        if host.camera is None:
            host.camera = cls()
        return host.camera

    def __init__(self):
        self.context = None
        self.stream = None

    def start_video_stream_mode(self, resolution, framerate, format):
        self.stop_video_stream_mode()
        self.resolution = resolution
        context = camera(resolution, framerate)
        self.stream = context.__enter__()
        self.context = context

    def read_video_stream(self, as_image=True):
        w,h = self.resolution
        data = read_yuv420(self.stream,w,h)
        end = w*h
        mid = end + end//4
        y = Image.frombytes("L",(w,h),bytes(data[:end]))
        u,v = [Image.frombytes("L",(w//2,h//2),bytes(plane)).resize((w,h),Image.Resampling.NEAREST)
               for plane in (data[end:mid],data[mid:])]
        return Image.merge("YCbCr",(y,u,v)).convert("RGB").rotate(active.get().get_value("camera_rotation"), expand=True)

    def stop_video_stream_mode(self):
        if self.context is not None:
            context, self.context = self.context, None
            self.stream = None
            context.__exit__(None,None,None)

    def start_single_frame_mode(self, resolution):
        self.start_video_stream_mode(resolution, 8, "rgb")

    def capture_frame(self):
        # Discard startup frames while the newly opened stream adjusts exposure.
        for _ in range(3):
            self.read_video_stream()
        return self.read_video_stream()

    stop_single_frame_mode = stop_video_stream_mode
