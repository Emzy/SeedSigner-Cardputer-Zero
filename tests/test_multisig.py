"""Public SeedSigner 2-of-3 fixtures through the CardputerZero screens."""
import unittest
from unittest.mock import patch
from test_signing import T, session, inject, PSBT, ScanScreen, DecodeQR, zxingcpp
from psbt_testing_util import create_output, repoint_at_a_different_quorum

DESCRIPTOR = T.MULTISIG_NATIVE_SEGWIT_DESCRIPTOR


def transaction():
    p = PSBT.from_string(T.MULTISIG_NATIVE_SEGWIT_1_INPUT)
    p.outputs = [create_output(T.MULTISIG_NATIVE_SEGWIT_CHANGE, 98999000),
                 create_output(T.MULTISIG_NATIVE_SEGWIT_RECEIVE, 1000000)]
    p.xpubs.clear()
    return p


def multisig_roundtrip(seed):
    from test_signing import frames, synthetic_camera
    host, images = session(["4"] + ["ok"]*8 + ["s"] + [None]*20 + ["back"], seed=seed)
    streams = [synthetic_camera(frames(transaction().to_string())), synthetic_camera([DESCRIPTOR])]
    with patch("seedsigner.gui.screens.scan_screens.camera", side_effect=streams):
        host.run("psbt")
    assert host.keyboard.flushed and host.multisig_wallet_descriptor is None
    assert host.psbt_parser is None and host.app.page.name == "Home"
    decoder = DecodeQR()
    for image in images[-21:]:
        code = zxingcpp.read_barcode(image)
        if code:
            decoder.add_data(code.text)
            if decoder.is_complete:
                return decoder.get_psbt(), images
    raise AssertionError("Missing multisig QR result")


class MultisigTests(unittest.TestCase):
    def test_two_cosigners(self):
        from embit.finalizer import finalize_psbt
        from embit.ec import Signature
        p = transaction()
        for seed in T.multisig_cosigner_seeds[:2]:
            signed, _ = multisig_roundtrip(seed)
            self.assertEqual(p.tx.serialize(),signed.tx.serialize())
            [(key,sig)] = signed.inputs[0].partial_sigs.items()
            self.assertEqual(p.inputs[0].bip32_derivations[key].fingerprint.hex(),seed.get_fingerprint())
            self.assertEqual(sig[-1],1)
            self.assertTrue(key.verify(Signature.parse(sig[:-1]),p.sighash(0)))
            p.inputs[0].partial_sigs.update(signed.inputs[0].partial_sigs)
        self.assertEqual(len(p.inputs[0].partial_sigs),2)
        self.assertIsNotNone(finalize_psbt(p))

    def test_inspect(self):
        host,_ = session(["ok"],seed=None)
        host.app.handle("6")
        host.app.handle("f")
        self.assertEqual(host.app.handle("6"),"descriptor")
        with inject(DESCRIPTOR):
            host.run("descriptor")
        self.assertIsNone(host.multisig_wallet_descriptor)
        self.assertEqual(host.app.page.name,"Home")

    def check_rejected(self, p, descriptor, expected):
        host,_ = session(["ok"]*12, seed=T.seed)
        scans = iter([p.to_string(),descriptor])
        def feed(screen):
            screen.options["decoder"].add_data(next(scans))
        with patch.object(ScanScreen,"display",feed), patch.object(PSBT,"sign_with") as sign, \
                patch.object(expected,"run",autospec=True,side_effect=expected.run) as warning:
            host.run("seed_psbt")
            warning.assert_called_once()
            sign.assert_not_called()
        self.assertFalse(host.keyboard.flushed)
        self.assertIsNone(host.multisig_wallet_descriptor)

    def test_wrong_wallet(self):
        from seedsigner.views.psbt_views import PSBTInputDescriptorMismatchView
        self.check_rejected(transaction(),T.MULTISIG_NESTED_SEGWIT_DESCRIPTOR,PSBTInputDescriptorMismatchView)

    def test_different_change_wallet(self):
        from seedsigner.views.psbt_views import PSBTAddressVerificationFailedView
        p = transaction()
        p.xpubs = PSBT.from_string(T.MULTISIG_NATIVE_SEGWIT_1_INPUT).xpubs
        repoint_at_a_different_quorum(p)
        p.xpubs.clear()
        self.check_rejected(p,DESCRIPTOR,PSBTAddressVerificationFailedView)

    def test_skip_requires_warning(self):
        from seedsigner.views.psbt_views import PSBTUnverifiedChangeWarningView as Warning
        from seedsigner.gui.screens.psbt_screens import CancelTransaction
        host,_ = session(["ok"]*4+["5","back","q"],seed=T.seed)
        with inject(transaction().to_string()), patch.object(PSBT,"sign_with") as sign, \
                patch.object(Warning,"run",autospec=True,side_effect=Warning.run) as warning:
            with self.assertRaises(CancelTransaction):
                host.run("seed_psbt")
            warning.assert_called_once()
            sign.assert_not_called()
