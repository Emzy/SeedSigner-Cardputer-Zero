"""Public optical fixtures only. No key handling or signing."""
from base64 import b64decode
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont

from .ur2.cbor_lite import CBOREncoder
from .ur2.ur import UR
from .ur2.ur_decoder import URDecoder
from .ur2.ur_encoder import UREncoder

STATIC = "CARDPUTERZERO-SEEDSIGNER-TEST-01"
PSBT = b64decode(Path(__file__).with_name("public.psbt.b64").read_bytes().strip(), validate=True)


def fixture():
    cbor = CBOREncoder()
    cbor.encodeBytes(PSBT)
    return UR("crypto-psbt", cbor.buf)


def fragments(message, size):
    encoder = UREncoder(UR(message.type, bytearray(message.cbor)), size)
    parts = []
    while not encoder.is_complete():
        parts.append(encoder.next_part().upper())
    return parts


INCOMING = fragments(fixture(), 48)


class Scan:
    def __init__(self):
        self.decoder = URDecoder()
        self.seen = set()
        self.frames = []
        self.status = "Find test QR"

    def receive(self, data):
        if self.frames:
            return
        if data == STATIC:
            self.frames = [STATIC]
            return
        # Reject arbitrary data before parsing, including other wallets' QR codes.
        if data not in INCOMING:
            self.status = "Test QR only"
            return
        if data not in self.seen and self.decoder.receive_part(data):
            self.seen.add(data)
        self.status = f"Read {len(self.seen)} / {len(INCOMING)}"
        if self.decoder.is_complete():
            if not self.decoder.is_success() or self.decoder.result_message() != fixture():
                raise ValueError("Fixture mismatch")
            self.frames = fragments(self.decoder.result_message(), 30)


def qr(text, limit):
    code = qrcode.QRCode(border=4, box_size=1, error_correction=qrcode.constants.ERROR_CORRECT_L)
    code.add_data(text, optimize=0)
    tiles = code.make_image().convert("RGB")
    scale = limit // tiles.width
    if scale < 2:
        raise ValueError("QR exceeds display capacity")
    side = tiles.width * scale
    return tiles.resize((side, side), Image.Resampling.NEAREST)


def font(size):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/System/Library/Fonts/Supplemental/Arial Bold.ttf"):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def screen(status, picture=None, returning=False, toggle=None):
    image = Image.new("RGB", (320, 170), "#101922")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 169, 169), fill="white" if returning else "#1a2934")
    if picture is not None:
        image.paste(picture, ((170-picture.width)//2, (170-picture.height)//2))
    draw.text((181, 14), "SeedSigner", font=font(19), fill="white")
    draw.text((182, 40), "QR TEST ONLY", font=font(13), fill="#ffb74b")
    draw.text((182, 78), status, font=font(16), fill="#66e5c4")
    if toggle:
        draw.text((182, 99), toggle, font=font(14), fill="white")
    draw.text((182, 121), "4   Scan QR", font=font(14), fill="white")
    draw.text((182, 144), "Esc   Back", font=font(14), fill="#b0bfce")
    return image


def output(frames, index, paused=False):
    toggle = ("8   Resume" if paused else "8   Pause") if len(frames) > 1 else None
    return screen(f"Echo {index+1} / {len(frames)}", qr(frames[index], 170), True, toggle)
