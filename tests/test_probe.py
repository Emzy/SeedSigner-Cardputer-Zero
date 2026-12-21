import base64
import io
import re
import struct
import unittest
from pathlib import Path

from PIL import Image, ImageSequence
import zxingcpp

from probe.device import layout, pixels
from probe.optics import INCOMING, STATIC, PSBT, Scan, URDecoder, output


def decode(image):
    result = zxingcpp.read_barcode(image.convert("RGB"))
    if not result:
        raise AssertionError("Unreadable QR")
    return result.text


class OpticsTests(unittest.TestCase):
    def test_browser_targets(self):
        page = Path("build/targets.html").read_text()
        targets = re.findall(r'"(iVBOR[^"]+)"', page)
        frames = [decode(Image.open(io.BytesIO(base64.b64decode(t)))) for t in targets]
        self.assertEqual(frames, [STATIC, *INCOMING])

    def test_static(self):
        scan = Scan()
        scan.receive(STATIC)
        self.assertEqual(decode(output(scan.frames, 0)), STATIC)

    def test_reassemble_after_loss_reorder_and_duplicates(self):
        scan = Scan()
        for part in INCOMING[1:][::-1] * 2:
            scan.receive(part)
        self.assertFalse(scan.frames)
        scan.receive(INCOMING[0])
        self.assertEqual(len(scan.frames), 8)
        decoder = URDecoder()
        with Image.open("build/echo.gif") as gif:
            self.assertEqual(gif.n_frames, 8)
            for i, frame in enumerate(ImageSequence.Iterator(gif)):
                self.assertEqual(frame.size, (320, 170))
                text = decode(frame)
                self.assertEqual(text, scan.frames[i])
                self.assertTrue(decoder.receive_part(text))
        message = decoder.result_message()
        self.assertEqual(message.type, "crypto-psbt")
        self.assertEqual(message.cbor, b"\x58\xdc" + PSBT)
        self.assertTrue(PSBT.startswith(b"psbt\xff"))

    def test_unsupported(self):
        scan = Scan()
        for value in ("", "other", "UR:CRYPTO-PSBT/1-999999/A", INCOMING[0][:-1]):
            scan.receive(value)
        self.assertFalse(scan.seen)
        self.assertFalse(scan.frames)


class DisplayTests(unittest.TestCase):
    def test_stride_and_offset(self):
        fixed = bytearray(80)
        struct.pack_into("<I", fixed, 48, 672)
        var = struct.pack("<17I", 320,170,336,180,4,2,16,0,11,5,0,5,6,0,0,5,0)
        self.assertEqual(layout(fixed, var), ("565", 672, 1352))
        with self.assertRaises(RuntimeError):
            layout(fixed, bytes(160))

    def test_channels(self):
        image = Image.new("RGB", (3,1))
        image.putdata([(255,0,0), (0,255,0), (0,0,255)])
        self.assertEqual(pixels(image, "565"), bytes.fromhex("00f8 e007 1f00"))
        self.assertEqual(pixels(image, "BGRA"), bytes.fromhex("0000ffff 00ff00ff ff0000ff"))
        self.assertEqual(pixels(image, "RGBA"), bytes.fromhex("ff0000ff 00ff00ff 0000ffff"))


class CameraTests(unittest.TestCase):
    def test_both_camera_previews(self):
        from unittest.mock import Mock, patch
        import time
        from probe.device import scan_camera
        gray = Image.new("L", (640, 480))
        for value, box in [(25,(0,0,320,240)), (85,(320,0,640,240)),
                           (145,(0,240,320,480)), (210,(320,240,640,480))]:
            gray.paste(value, box)
        for seed in (False, True):
            panel, keyboard = Mock(), Mock()
            keyboard.next.side_effect = [None, "back"]
            with patch("probe.device.camera"), patch("probe.device.luminance", return_value=gray), \
                    patch("zxingcpp.read_barcode", return_value=None) as decode:
                scan_camera(panel, keyboard, time.monotonic()+10, seed=seed)
            self.assertIs(decode.call_args.args[0], gray)
            frame = panel.show.call_args.args[0]
            self.assertEqual([frame.getpixel((x,y))[0] for y in (45,125) for x in (40,130)],
                             [210,145,85,25])

    def test_yuv_stream(self):
        import tempfile
        from probe.device import scan_frame
        from probe.optics import qr
        scan = Scan()
        with tempfile.TemporaryFile() as stream:
            for part in INCOMING:
                gray = Image.new("L", (640, 480), 180)
                gray.paste(qr(part, 400), (120, 40))
                stream.write(gray.tobytes() + bytes([128]) * (640*480//2))
            stream.seek(0)
            for part in INCOMING:
                self.assertEqual(scan_frame(stream, scan).size, (320,170))
            self.assertEqual(len(scan.frames), 8)
            with self.assertRaises(OSError):
                scan_frame(stream, scan)


class NavigationTests(unittest.TestCase):
    def test_key_events(self):
        from types import SimpleNamespace
        from probe.device import actions
        batch = [SimpleNamespace(type=t, code=c, value=v) for t,c,v in
                 [(1,5,1),(1,5,2),(1,5,0),(0,0,1),(1,6,1),(1,7,1),(1,8,1),(1,9,1),(1,1,1)]]
        self.assertEqual(actions(batch), ["4","5","6","7","8","back"])

    def test_menu_round_trip(self):
        from unittest.mock import patch
        from probe.device import calibration
        from probe.app import run
        rendered = []
        class Panel:
            def show(self, frame):
                rendered.append(frame)
        steps = ["6","8","6","back","4","8","8",None,"back","5","back","back","back","back"]
        with patch("probe.device.Keyboard.next", side_effect=steps):
            run(Panel(), None)
        rendered = rendered[2:-2]
        self.assertEqual(rendered[1], calibration())
        self.assertEqual(rendered[-1].size, (320,170))
        self.assertEqual(decode(rendered[3]), decode(rendered[4]))
        self.assertNotEqual(decode(rendered[3]), decode(rendered[6]))
        self.assertEqual(decode(rendered[-2]), STATIC)
