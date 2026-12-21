"""CardputerZero capture surface used by the upstream ScanView."""
import time
from PIL import Image, ImageDraw

from probe.device import camera, camera_preview, luminance, remaining
from probe.wallet_ui import Screen
from seedsigner.models.decode_qr import DecodeQRStatus
from seedsigner.models.qr_type import QRType


class ScanScreen(Screen):
    def display(self):
        decoder = self.options["decoder"]
        deadline = time.monotonic() + self.host.app.timeout
        title = self.options["instructions_text"]
        self.start_frame(title)
        self.label(12,80,"Starting camera...")
        self.host.display.show(self.image)
        with camera() as stream:
            while not decoder.is_complete:
                remaining(deadline)
                if self.host.keyboard.next(0) == "back":
                    return False
                gray = luminance(stream)
                if self.options.get("confirming_backup"):
                    from probe.qr_camera import feed_seedqr
                    status = feed_seedqr(decoder,decoder.extract_qr_data(gray,is_binary=True))
                    if status != DecodeQRStatus.FALSE:
                        # The upstream view handles success, mismatch and invalid QR.
                        return True
                else:
                    raw = decoder.extract_qr_data(gray,is_binary=True)
                    status = decoder.add_data(raw)
                    # SeedQrDecoder reads groups of four and can ignore trailing bytes.
                    if decoder.qr_type == QRType.SEED__SEEDQR and decoder.is_complete:
                        if len(raw) not in (48,96) or not raw.isdigit():
                            raise ValueError("Malformed numeric SeedQR")
                    if decoder.is_sign_message and decoder.is_complete:
                        # The upstream decoder splits on every "ascii:". Refuse a
                        # request if any signed bytes would be lost in parsing.
                        from .psbt_screens import UnsupportedTransaction
                        data = decoder.get_qr_data()
                        if not data["message"] or raw.partition(b"ascii:")[2] != data["message"].encode():
                            raise UnsupportedTransaction("Empty or ambiguous message. Nothing signed.")
                if decoder.is_invalid:
                    return True  # ScanView routes to ScanInvalidQRTypeView.
                if status == DecodeQRStatus.INVALID:
                    raise ValueError("Invalid QR")
                self.image = Image.new("RGB",(320,170))
                self.draw = ImageDraw.Draw(self.image)
                self.image.paste(camera_preview(gray, self.host.get_value("camera_rotation")), (0,21))
                self.label(180,23,title,13 if self.options.get("confirming_backup") else 14)
                self.label(180,54,"TEST ONLY",13,"#ff9900")
                progress = decoder.get_percent_complete()
                self.label(180,91,f"{progress}%" if progress else "Find QR",16)
                self.label(180,145,"Esc  Cancel",13)
                self.host.display.show(self.image)


def confirm_compact_seed(decoder):
    # CompactSeedQR has no format marker. Even unrelated binary QRs can match.
    if decoder.qr_type != QRType.SEED__COMPACTSEEDQR:
        return True
    count = len(decoder.get_seed_phrase())
    return Screen().select("Possible CompactSeedQR", ["Cancel", "Review seed"],
                           [f"{count} words   /   Public tests only",
                            "Other QR data can match this format."]) == 1
