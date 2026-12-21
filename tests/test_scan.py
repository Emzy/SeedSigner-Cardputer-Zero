"""Universal Home scan with simulated raw camera frames and public test vectors."""
import unittest
from unittest.mock import patch

from probe.app import Page, render
from probe import wallet_ui
from seedsigner.gui.screens.psbt_screens import UnsupportedTransaction
from seedsigner.models.seed import InvalidSeedException
from test_signing import session, synthetic_camera, PSBT, frames
from test_backup import example_seed, payload
from test_addresses import SearchKeys, SINGLE, RECEIVE, DESCRIPTOR
from test_message import REQUEST, public_seed


def home_scan(parts, events=(), seed=None, settings=None):
    host, images = session([], seed)
    host.app.pages = [Page("Home")]
    host.keyboard = SearchKeys(events)
    for key,value in (settings or {}).items():
        host.set_value(key,value)
    streams = [synthetic_camera(part if isinstance(part,list) else [part]) for part in parts]
    with patch("seedsigner.gui.screens.scan_screens.camera",side_effect=streams):
        host.run(host.app.handle("4"))
    return host, images


class UniversalScanTests(unittest.TestCase):
    def test_seed_formats(self):
        for size in (16,32):
            seed = example_seed(size)
            words = seed.mnemonic_list
            for data in (payload(seed,False),payload(seed,True)," ".join(words),
                         " ".join(w[:4] for w in words)):
                with self.subTest(size=size,compact=isinstance(data,bytes)):
                    host,_ = home_scan([data], ["5"] if isinstance(data,bytes) else [])
                    app = host.app
                    self.assertEqual(app.page.name,"Finalize")
                    self.assertEqual(app.pending_fp,seed.get_fingerprint())
                    self.assertEqual(app.storage.pending_seed.mnemonic_list,words)
                    self.assertFalse(app.storage.seeds)
                    self.assertEqual(render(app).size,(320,170))
                    app.handle("4")
                    self.assertEqual(app.page.name,"Seed options")

    def test_cancel_seed(self):
        host,_ = home_scan([payload(public_seed(),False)])
        host.app.handle("back")
        self.assertEqual(host.app.page.name,"Home")
        self.assertIsNone(host.storage.pending_seed)
        host,_ = home_scan([b"unrelated1234567"],["ok"])
        self.assertEqual(host.app.page.name,"Home")
        self.assertIsNone(host.storage.pending_seed)

    def test_passphrase_timeout(self):
        host,_ = session([None],None)
        host.set_value("passphrase","R")
        with patch("seedsigner.gui.screens.scan_screens.camera",
                   return_value=synthetic_camera([payload(public_seed(),False)])):
            with self.assertRaises(TimeoutError):
                host.run(host.app.handle("4"))
        self.assertIsNone(host.storage.pending_seed)

    def test_bad_numeric(self):
        for data in ("0000"*12,payload(public_seed(),False)+"0"):
            with self.assertRaises((InvalidSeedException,ValueError)):
                home_scan([data])

    def test_address(self):
        for target in (SINGLE,"bitcoin:"+SINGLE+"?amount=0.1",RECEIVE):
            with patch.object(wallet_ui.SeedAddressVerificationSuccessScreen,"display",return_value=0) as success:
                if target == RECEIVE:
                    host,_ = home_scan([target,DESCRIPTOR],["4","ok"])
                else:
                    host,_ = home_scan([target],["4"],public_seed())
                success.assert_called_once()
                self.assertIsNone(host.unverified_address)

    def test_address_load_seed(self):
        with patch("probe.transaction.scan_camera",return_value=payload(public_seed(),False)):
            host,_ = home_scan([SINGLE],["4","4","ok"])
        self.assertEqual(host.app.fingerprints,[public_seed().get_fingerprint()])

    def test_descriptor(self):
        host,_ = home_scan([DESCRIPTOR],["ok"])
        self.assertIsNone(host.multisig_wallet_descriptor)
        self.assertEqual(host.app.page.name,"Home")

    def test_psbt_cancel(self):
        with patch.object(PSBT,"sign_with") as sign:
            host,_ = home_scan([frames()],["back"])
            sign.assert_not_called()
        self.assertIsNone(host.psbt)

    def test_message_disabled(self):
        with self.assertRaisesRegex(UnsupportedTransaction,"disabled"):
            home_scan([REQUEST],settings={"message_signing":"D"})

    def test_dedicated_psbt_rejects_seed(self):
        host,_ = session([])
        with patch("seedsigner.gui.screens.scan_screens.camera",
                   return_value=synthetic_camera([payload(public_seed(),False)])):
            with self.assertRaises(UnsupportedTransaction):
                host.run("seed_psbt")
        self.assertIsNone(host.storage.pending_seed)
