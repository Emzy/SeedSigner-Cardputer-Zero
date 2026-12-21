"""Run from an idle, unlocked home screen. Restore the initial pixels on exit."""
import time
from probe.device import Display, calibration, pixels
from probe.app import App, render
from probe.optics import fixture, fragments, output
from PIL import Image
import zxingcpp


def check():
    frames = fragments(fixture(), 30)
    images = [calibration(), render(App())] + [output(frames, i) for i in range(len(frames))]
    with open("/dev/fb0", "r+b", buffering=0) as fb:
        panel = Display(fb)
        if (panel.mode, panel.stride, panel.start) != ("565", 640, 0):
            raise RuntimeError("Requires contiguous RGB565")
        original = fb.read(108800)
        if len(original) != 108800:
            raise RuntimeError("Cannot preserve display")
        try:
            for i, image in enumerate(images):
                panel.show(image)
                time.sleep(0.35 if i >= 2 else 1.5)
                fb.seek(0)
                data = fb.read(108800)
                if data != pixels(image, "565"):
                    raise RuntimeError("Display changed during test")
                if i >= 2:
                    result = zxingcpp.read_barcode(Image.frombytes("RGB", image.size, data, "raw", "BGR;16"))
                    if not result or result.text != frames[i-2]:
                        raise RuntimeError("QR failed after framebuffer readback")
            print("Panel readback passed for calibration, menu and eight QR frames")
        finally:
            fb.seek(0)
            if fb.write(original) != len(original):
                raise IOError("Incomplete restore")


if __name__ == "__main__":
    check()
