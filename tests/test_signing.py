"""Simulate optical input with public upstream fixtures and decode LCD output."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import zxingcpp
from PIL import Image

from embit.psbt import PSBT
from embit.finalizer import finalize_psbt
from probe.app import App
from probe.optics import qr
from seedsigner.controller import Controller
from seedsigner.models.encode_qr import UrPsbtQrEncoder
from seedsigner.models.decode_qr import DecodeQR
from seedsigner.models.settings_definition import SettingsConstants as C
from seedsigner.gui.screens.psbt_screens import CancelTransaction, PSBTFinalizeScreen
from seedsigner.gui.screens.scan_screens import ScanScreen

sys.path.insert(0,str(Path(__file__).parent / "upstream"))
from psbt_testing_util import PSBTTestData as T

PUBLIC = T.SINGLE_SIG_NATIVE_SEGWIT_2_INPUTS


def frames(payload=PUBLIC):
    encoder = UrPsbtQrEncoder(psbt=PSBT.from_string(payload), qr_density=C.DENSITY__HIGH)
    return [encoder.next_part() for _ in range(encoder.seq_len())]


def synthetic_camera(parts=None):
    stream = tempfile.TemporaryFile()
    parts = parts or frames()
    for part in [parts[-1], *parts]:
        image = qr(part, 450)
        gray = Image.new("L", (640,480), 165)
        gray.paste(image, ((640-image.width)//2,(480-image.height)//2))
        stream.write(gray.transpose(Image.Transpose.ROTATE_180).tobytes() + bytes(640*480//2))
    stream.seek(0)
    return stream


class Keys:
    def __init__(self, events):
        self.events = iter(events)
        self.pending = []
        self.flushed = False

    def next(self, timeout):
        if timeout == 0:
            return None
        return next(self.events)

    def discard_buffered(self):
        self.flushed = True


def session(events, seed=T.two_input_seed):
    app = App()
    app.network = C.REGTEST
    if seed:
        app.storage.set_pending_seed(seed)
        app.show_seed(app.storage.finalize_pending_seed())
    images = []
    host = Controller(app,SimpleNamespace(show=images.append),Keys(events))
    return host, images


def inject(data):
    def feed(screen):
        screen.options["decoder"].add_data(data)
    return patch.object(ScanScreen,"display",feed)


def signed_roundtrip():
    host,images = session(["4"]+["ok"]*6+["s"]+[None]*20+["back"])
    with patch("seedsigner.gui.screens.scan_screens.camera",side_effect=synthetic_camera):
        host.run("psbt")
    assert host.keyboard.flushed and host.psbt is None and host.app.page.name == "Home"
    decoder = DecodeQR()
    for image in images:
        code = zxingcpp.read_barcode(image)
        if code and code.text.startswith("UR:CRYPTO-PSBT/") and image.getpixel((0,0)) == (255,255,255):
            decoder.add_data(code.text)
            if decoder.is_complete:
                break
    signed = decoder.get_psbt()
    assert signed is not None
    return signed, images


class SigningTests(unittest.TestCase):
    def test_roundtrip(self):
        signed,_ = signed_roundtrip()
        original = PSBT.from_string(PUBLIC)
        self.assertEqual(original.tx.serialize(),signed.tx.serialize())
        for i, inp in enumerate(signed.inputs):
            self.assertEqual(len(inp.partial_sigs),1)
            key, sig = next(iter(inp.partial_sigs.items()))
            self.assertIn(key, original.inputs[i].bip32_derivations)
            self.assertEqual(sig[-1],1)
            from embit.ec import Signature
            self.assertTrue(key.verify(Signature.parse(sig[:-1]), original.sighash(i)))
            original.inputs[i].partial_sigs.update(inp.partial_sigs)
        self.assertIsNotNone(finalize_psbt(original))

    def test_cancel_after_back_and_recheck(self):
        host,_ = session(["ok"]*6 + ["back","ok","ok","q"])
        with inject(PUBLIC), patch.object(PSBT,"sign_with") as sign:
            with self.assertRaises(CancelTransaction):
                host.run("seed_psbt")
            sign.assert_not_called()
        self.assertTrue(host.keyboard.flushed)
        self.assertIsNone(host.psbt_parser)

    def test_wrong_seed(self):
        host,_ = session(["4","ok","back"],seed=T.seed)
        with inject(PUBLIC), patch.object(PSBT,"sign_with") as sign:
            host.run("psbt")
            sign.assert_not_called()
        self.assertFalse(host.keyboard.flushed)

    def test_bad_output(self):
        p = PSBT.from_string(PUBLIC)
        p.outputs[0].script_pubkey = p.outputs[2].script_pubkey
        host,_ = session(["ok"]*8)
        with inject(p.to_string()), patch.object(PSBT,"sign_with") as sign:
            host.run("seed_psbt")
            sign.assert_not_called()
        self.assertEqual(host.app.page.name,"Home")
        self.assertFalse(host.keyboard.flushed)

    def test_timeout(self):
        host,_ = session(["ok"]*6+[None])
        with inject(PUBLIC), patch.object(PSBT,"sign_with") as sign:
            with self.assertRaises(TimeoutError):
                host.run("seed_psbt")
            sign.assert_not_called()
        self.assertIsNone(host.psbt)

    def test_high_fee_warning(self):
        p = PSBT.from_string(PUBLIC)
        p.outputs[2].value = 100
        host,_ = session(["ok","back","back","back"])
        with inject(p.to_string()), patch.object(PSBT,"sign_with") as sign:
            from seedsigner.views.psbt_views import PSBTWarningView
            with patch.object(PSBTWarningView,"run",autospec=True,side_effect=PSBTWarningView.run) as warning:
                host.run("seed_psbt")
                warning.assert_called_once()
            sign.assert_not_called()

    def test_load_seedqr_after_psbt(self):
        from seedsigner.models.encode_qr import SeedQrEncoder
        data = SeedQrEncoder(mnemonic=T.two_input_seed.mnemonic_list).next_part()
        host,_ = session(["4","4","back"],seed=None)
        with inject(PUBLIC), patch("probe.transaction.scan_camera",return_value=data):
            host.run("psbt")
        self.assertEqual(host.app.fingerprints, ["394aed14"])
        self.assertEqual(host.app.page.name, "Home")

    def test_manual_seed_after_psbt(self):
        events = ["5"]
        for word in T.two_input_seed.mnemonic_list:
            events.extend([*word,"ok"])
        host,_ = session(events + ["4","back"],seed=None)
        with inject(PUBLIC):
            host.run("psbt")
        self.assertEqual(host.app.fingerprints, ["394aed14"])

    def test_reject_wrong_qr(self):
        stream = tempfile.TemporaryFile()
        gray = Image.new("L", (640,480), 165)
        gray.paste(qr("UNRELATED",300),(100,80))
        stream.write(gray.tobytes()+bytes(640*480//2))
        stream.seek(0)
        host,_ = session(["ok"])
        with patch("seedsigner.gui.screens.scan_screens.camera",return_value=stream), patch.object(PSBT,"sign_with") as sign:
            host.run("scan_qr")
            self.assertEqual(host.app.page.name, "Home")
            sign.assert_not_called()
