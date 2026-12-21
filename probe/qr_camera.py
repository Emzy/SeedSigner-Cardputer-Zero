"""Frame adapter for SeedSigner's pyzbar interface on Gh0st OS."""
from types import SimpleNamespace
import zxingcpp


class ZBarSymbol:
    QRCODE = zxingcpp.BarcodeFormat.QRCode


class pyzbar:
    @staticmethod
    def decode(image, symbols, binary):
        result = zxingcpp.read_barcode(image, formats=symbols[0])
        if not result:
            return []
        return [SimpleNamespace(data=result.bytes if binary else result.text)]


def feed_seedqr(decoder, data):
    """Route one raw camera result to SeedSigner's dedicated seed decoder."""
    from seedsigner.models.decode_qr import DecodeQRStatus, SeedQrDecoder
    from seedsigner.models.qr_type import QRType
    if data is None:
        return DecodeQRStatus.FALSE
    # In a seed-only flow valid compact bytes can also look like an address
    # or other text. Avoid general-purpose text detection for binary payloads.
    if isinstance(data,bytes) and len(data) in (16,32):
        decoder.qr_type = QRType.SEED__COMPACTSEEDQR
    elif len(data) in (48,96) and data.isascii() and data.isdigit():
        decoder.qr_type = QRType.SEED__SEEDQR
    else:
        return DecodeQRStatus.INVALID
    decoder.decoder = SeedQrDecoder(decoder.wordlist_language_code)
    status = decoder.decoder.add(data,decoder.qr_type)
    decoder.complete = status == DecodeQRStatus.COMPLETE
    return status
