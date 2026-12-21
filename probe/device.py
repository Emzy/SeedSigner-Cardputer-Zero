"""Linux ARM64 device adapters for the optical test."""
import os
import select
import signal
import struct
import subprocess
import time
from contextlib import contextmanager
from fcntl import ioctl

from PIL import Image, ImageDraw, ImageOps

from .optics import STATIC, Scan, fixture, font, fragments, output, screen


def layout(fixed, variable):
    # Linux fb_fix_screeninfo on aarch64 and fb_var_screeninfo.
    stride, = struct.unpack_from("<I", fixed, 48)
    width, height, vw, vh, x, y, bits, gray = struct.unpack_from("<8I", variable)
    channels = struct.unpack_from("<9I", variable, 32)
    formats = {(16, (11,5,0, 5,6,0, 0,5,0)): "565",
               (32, (16,8,0, 8,8,0, 0,8,0)): "BGRA",
               (32, (0,8,0, 8,8,0, 16,8,0)): "RGBA"}
    mode = formats.get((bits, channels))
    if (not mode or gray or (width, height) != (320, 170) or
            x + width > vw or y + height > vh or stride < (x + width) * (bits // 8)):
        raise RuntimeError(f"Unsupported framebuffer {width}x{height}, {bits} bits, stride {stride}")
    return mode, stride, y * stride + x * (bits // 8)


def pixels(image, mode):
    if mode == "565":
        import numpy as np
        rgb = np.asarray(image, dtype=np.uint16)
        packed = ((rgb[:,:,0] >> 3) << 11) | ((rgb[:,:,1] >> 2) << 5) | (rgb[:,:,2] >> 3)
        return packed.astype("<u2").tobytes()
    return image.convert("RGBA").tobytes("raw", mode)


class Display:
    def __init__(self, fb):
        self.fb = fb
        self.mode, self.stride, self.start = layout(
            ioctl(fb, 0x4602, bytes(80)), ioctl(fb, 0x4600, bytes(160)))

    def show(self, image):
        data = pixels(image, self.mode)
        row = len(data) // 170
        if row == self.stride:
            self.fb.seek(self.start)
            if self.fb.write(data) != len(data):
                raise IOError("Incomplete display write")
            return
        for line in range(170):
            self.fb.seek(self.start + line * self.stride)
            if self.fb.write(data[line*row:(line+1)*row]) != row:
                raise IOError("Incomplete display write")


@contextmanager
def camera(resolution=(640, 480), framerate=8):
    # rpicam-apps-core ships on the device. Read one planar YUV420 stream
    # directly from its pipe, keeping camera data off disk.
    args = ["/usr/bin/rpicam-vid", "--nopreview", "--timeout", "0",
            "--width", str(resolution[0]), "--height", str(resolution[1]), "--framerate", str(framerate),
            "--codec", "yuv420", "--output", "-"]
    with subprocess.Popen(args, stdout=subprocess.PIPE, bufsize=0) as cam:
        try:
            yield cam.stdout
        finally:
            cam.terminate()
            try:
                cam.wait(timeout=2)
            except subprocess.TimeoutExpired:
                cam.kill()


def read_yuv420(stream, width, height):
    remaining = width * height * 3 // 2
    data = bytearray()
    while remaining:
        if not select.select([stream], [], [], 5)[0]:
            raise TimeoutError("Camera timed out")
        chunk = stream.read(remaining)
        if not chunk:
            raise OSError("Camera stopped")
        data.extend(chunk)
        remaining -= len(chunk)
    return data


def luminance(stream):
    data = read_yuv420(stream, 640, 480)
    return Image.frombytes("L", (640, 480), bytes(data[:640 * 480]))


def camera_preview(gray, rotation=180):
    # The CardputerZero sensor is inverted relative to the LCD. Rotate only
    # the scaled preview so the full-resolution decoder input stays unchanged.
    return ImageOps.contain(gray, (170, 170)).rotate(rotation, expand=True)


def scan_frame(cam, scan, rotation=180):
    import zxingcpp
    gray = luminance(cam)
    result = zxingcpp.read_barcode(gray, formats=zxingcpp.BarcodeFormat.QRCode)
    if result:
        scan.receive(result.text)
    return screen(scan.status, camera_preview(gray, rotation))


def calibration():
    image = Image.new("RGB", (320,170), "#101922")
    draw = ImageDraw.Draw(image)
    for i, color in enumerate(("red", "lime", "blue")):
        draw.rectangle((4+104*i, 4, 107+104*i, 136), fill=color)
    draw.text((8, 142), "R     G     B", font=font(15), fill="white")
    draw.text((220, 142), "Esc  Back", font=font(15), fill="white")
    draw.rectangle((0,0,319,169), outline="white")
    return image


SHIFT = str.maketrans("1234567890-=[]\\;',./`", "!@#$%^&*()_+{}|:\"<>?~")
# CardputerZero SYM+N is evdev KEY_HENKAN (92), mapped to slash by
# tca8418_keypad_m5stack_keymap.map. Raw evdev bypasses the console keymap.
PUNCT = {92:"/",12:"-",13:"=",26:"[",27:"]",39:";",40:"'",41:"`",43:"\\",51:",",52:".",53:"/"}


def actions(events, held=None):
    from .app import key_name
    if held is None:
        held = set()
    result = []
    for e in events:
        if e.type != 1:
            continue
        if e.code in (42,54):
            if e.value:
                held.add(e.code)
            else:
                held.discard(e.code)
        elif e.value == 1:
            key = key_name(e.code) or PUNCT.get(e.code)
            if key:
                if held and len(key) == 1:
                    key = key.upper().translate(SHIFT)
                result.append(key)
    return result


class Keyboard:
    def __init__(self, keys):
        self.keys = keys
        self.pending = []
        self.held = set()

    def discard_buffered(self):
        self.pending.clear()
        while select.select([self.keys], [], [], 0)[0]:
            actions(self.keys.read(), self.held)

    def next(self, timeout):
        until = time.monotonic() + timeout
        while not self.pending:
            delay = max(0, until - time.monotonic())
            if not select.select([self.keys], [], [], delay)[0]:
                return None
            self.pending.extend(actions(self.keys.read(), self.held))
            if not self.pending and time.monotonic() >= until:
                return None
        return self.pending.pop(0)


def remaining(deadline):
    delay = deadline - time.monotonic()
    if delay <= 0:
        raise TimeoutError
    return delay


def scan_camera(display, keyboard, deadline, seed=False, rotation=180):
    import zxingcpp
    scan = Scan()
    display.show(screen("Opening..."))
    try:
        with camera() as cam:
            while not scan.frames:
                remaining(deadline)
                action = keyboard.next(0)
                if action == "back":
                    return None
                if action == "4":
                    scan = Scan()
                if seed:
                    gray = luminance(cam)
                    result = zxingcpp.read_barcode(gray, formats=zxingcpp.BarcodeFormat.QRCode)
                    if result:
                        return result.bytes
                    display.show(screen("SeedQR", camera_preview(gray, rotation)))
                else:
                    display.show(scan_frame(cam, scan, rotation))
    except TimeoutError:
        if time.monotonic() >= deadline:
            raise
        display.show(screen("Camera timeout"))
        keyboard.next(3)
        return None
    except (OSError, RuntimeError, ImportError):
        display.show(screen("Camera error"))
        keyboard.next(3)
        return None
    return scan.frames


def show_tool(display, keyboard, action, deadline, rotation=180):
    if action == "colors":
        display.show(calibration())
        while keyboard.next(remaining(deadline)) != "back":
            pass
        return
    while True:
        if action == "scan":
            frames = scan_camera(display, keyboard, deadline, rotation=rotation)
        elif action == "animated":
            frames = fragments(fixture(), 30)
        else:
            frames = [STATIC]
        if not frames:
            return
        images = [output(frames, i) for i in range(len(frames))]
        index, paused = 0, False
        while True:
            display.show(output(frames, index, paused=True) if paused else images[index])
            delay = remaining(deadline)
            event = keyboard.next(delay if paused or len(images) == 1 else min(delay, 0.30))
            remaining(deadline)
            if event == "back":
                return
            if event == "4":
                action = "scan"
                break
            if event == "8" and len(images) > 1:
                paused = not paused
            elif not paused:
                index = (index + 1) % len(images)


def terminate(*_):
    raise SystemExit


def main():
    from evdev import InputDevice
    signal.signal(signal.SIGTERM, terminate)
    path = os.getenv("LV_LINUX_KEYBOARD_DEVICE", "/dev/input/by-path/platform-3f804000.i2c-event")
    with open(os.getenv("LV_LINUX_FBDEV_DEVICE", "/dev/fb0"), "r+b", buffering=0) as fb:
        display = Display(fb)
        keys = InputDevice(path)
        try:
            try:
                from .app import run
                run(display, keys)
            except Exception:
                display.show(screen("Device error"))
                time.sleep(3)
                raise SystemExit(1) from None
        finally:
            keys.close()
            display.show(Image.new("RGB", (320, 170)))


if __name__ == "__main__":
    main()
