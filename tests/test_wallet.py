"""Public examples only. Exercise the original views through the LCD adapter."""
from types import SimpleNamespace
import unittest

import zxingcpp
from urtypes.crypto import Account

from probe.app import App
from probe.device import actions
from probe.ur2.ur_decoder import URDecoder
from seedsigner.controller import Controller
from seedsigner.models.settings_definition import SettingsConstants as C


def example(pending=False):
    app = App()
    for key in ("5474" if pending else "54744"):
        app.handle(key)
    return app


def flow(app, shortcut, keys):
    action = app.handle(shortcut)
    images = []
    events = iter(keys)
    session = Controller(app, SimpleNamespace(show=images.append),
                         SimpleNamespace(next=lambda timeout: next(events)))
    session.run(action)
    assert not session.back_stack and session.address_explorer_data is None
    return images


def decoded(images):
    return [result.text for image in images if (result := zxingcpp.read_barcode(image))]


class WalletTests(unittest.TestCase):
    def test_passphrase_review_and_use(self):
        app = example(True)
        flow(app, "7", [*"TREZOR", "ok", "back", "delete", "R", "ok", "ok"])
        self.assertEqual(app.fingerprints, ["b4e3f5ed"])
        self.assertEqual(app.storage.seeds[0].passphrase, "TREZOR")
        self.assertIsNone(app.storage.pending_seed)
        images = flow(app, "7", ["4","4","5","ok","ok","back"])
        self.assertTrue(decoded(images)[0].startswith("[b4e3f5ed/84'/0'/0']zpub"))

    def test_discard_passphrase(self):
        app = example(True)
        flow(app,"7",[*"Demo ", "next","ok","back","5"])
        self.assertEqual(app.page.name,"Finalize")
        self.assertFalse(app.storage.pending_seed.has_passphrase)
        self.assertEqual(app.storage.pending_seed.get_fingerprint(), "73c5da0a")

    def test_passphrase_input(self):
        def event(code, value=1):
            return SimpleNamespace(type=1, code=code, value=value)
        held = set()
        self.assertEqual(actions([event(42),event(44)],held), ["Z"])
        self.assertEqual(actions([event(2),event(42,0),event(33)],held), ["!", "f"])
        app = example(True)
        flow(app,"7",[*" zXcf4 ", "next","ok","ok","ok"])
        self.assertEqual(app.storage.seeds[0].passphrase, " zXcf4 !")

    def test_receive_change_and_next_page(self):
        app = example()
        images = flow(app, "6", ["4","4","4","back","f","ok","4","back",
                                 "back","back","5","4","back","back","back","back"])
        receive, next_page, change = decoded(images)
        self.assertEqual(receive,"bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu")
        self.assertNotEqual(next_page, receive)
        self.assertEqual(change,"bc1q8c6fshw2dlwun7ekn9qwf37cu2rn755upcp6el")
        self.assertEqual(app.page.name,"Seed options")

    def test_scripts_and_network(self):
        for network,script,prefix in [(C.MAINNET,"5","3"), (C.MAINNET,"6","1"),
                                      (C.MAINNET,"7","bc1p"), (C.TESTNET,"4","tb1q"),
                                      (C.REGTEST,"4","bcrt1q")]:
            app = example()
            app.network = network
            images = flow(app, "6",[script,"4","4","back","back","back","back"])
            self.assertTrue(decoded(images)[0].startswith(prefix))

    def test_export_formats(self):
        static, = decoded(flow(example(),"7",["4","4","5","ok","ok","back"]))
        self.assertTrue(static.startswith("[73c5da0a/84'/0'/0']zpub"))
        specter = decoded(flow(example(),"7",["4","4","6","ok","ok",None,None,"back"]))
        self.assertEqual("".join(part.split(" ",1)[1] for part in specter),static)
        parts = decoded(flow(example(),"7",["4","4","4","ok","ok",None,None,None,"back"]))
        decoder = URDecoder()
        for part in parts:
            self.assertTrue(decoder.receive_part(part))
        self.assertTrue(decoder.is_complete())
        message = decoder.result_message()
        self.assertEqual(message.type, "crypto-account")
        account = Account.from_cbor(message.cbor)
        self.assertEqual(account.master_fingerprint.hex(),"73c5da0a")

    def test_multisig_and_warning_cancel(self):
        app = example()
        app.network = C.TESTNET
        self.assertFalse(decoded(flow(app,"7",["5","4","5","back","back","back","back"])))
        self.assertEqual(app.page.name,"Seed options")
        static, = decoded(flow(app,"7",["5","4","5","ok","ok","back"]))
        self.assertTrue(static.startswith("[73c5da0a/48'/1'/0'/2']Vpub"))
        self.assertEqual(app.page.name,"Home")
