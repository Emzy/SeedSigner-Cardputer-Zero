"""One bounded optical test. No display writes, saved images or payload logging."""
import time
from probe.device import camera, scan_frame, Display, pixels
from probe.optics import Scan, output, INCOMING, fixture, URDecoder
from PIL import Image
import zxingcpp


def main():
    with open("/dev/fb0", "rb") as fb:
        mode = Display(fb).mode
    scan = Scan()
    count = 0
    start = time.monotonic()
    with camera() as stream:
        while time.monotonic() - start < 45 and not scan.frames:
            previous = len(scan.seen)
            scan_frame(stream, scan)
            count += 1
            if len(scan.seen) != previous:
                print("Received", len(scan.seen), "of", len(INCOMING), flush=True)
    print("Frames processed", count, "elapsed seconds", round(time.monotonic() - start, 2))
    if not scan.frames:
        raise SystemExit("No complete fixture within 45 seconds")
    decoded = URDecoder()
    for i, text in enumerate(scan.frames):
        image = output(scan.frames, i)
        if mode == "565":
            image = Image.frombytes("RGB", image.size, pixels(image, mode), "raw", "BGR;16")
        result = zxingcpp.read_barcode(image)
        if not result or result.text != text:
            raise SystemExit("Unreadable rendered frame")
        if len(scan.frames) > 1:
            decoded.receive_part(result.text)
    if len(scan.frames) > 1 and decoded.result_message() != fixture():
        raise SystemExit("Output mismatch")
    print("Verified", len(scan.frames), "rendered output frames")


if __name__ == "__main__":
    main()
