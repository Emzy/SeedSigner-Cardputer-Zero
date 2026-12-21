"""Public SeedSigner vectors through the CardputerZero keyboard and LCD."""
import unittest
from unittest.mock import patch

from embit import bip32
from embit.ec import Signature
from probe.app import App
from seedsigner.models.seed import ElectrumSeed
from seedsigner.models.decode_qr import DecodeQR
from test_signing import session, Keys, inject, PSBT
from test_wallet import example, flow, decoded
from electrum_fixture import WORDS, PSBT_DATA

PUBLIC = "regular reject rare profit once math fringe chase until ketchup century escape"
PROFILE = ("settings::v1 name=Electrum_Lab network=R electrum=E scripts=nat,nes,leg,tr,cus "
           "denom=sats bip85=E message_signing=E xpub_qr=urca,sta,spl")


def enter(words):
    return ["ok"] + [key for word in words.split() for key in [*word, "ok"]]


def load(events=None):
    host,images = session(enter(PUBLIC) if events is None else events,None)
    host.set_value("electrum_seeds","E")
    for key in "54f":
        host.app.handle(key)
    host.run(host.app.handle("ok"))
    return host,images


class PathTests(unittest.TestCase):
    def test_load(self):
        h,_ = load()
        app = h.app
        self.assertEqual(app.pending_fp,"4d09c771")
        self.assertEqual(app.choices()[-1],"Custom Extension")
        app.handle("4")
        self.assertIsInstance(app.storage.seeds[0],ElectrumSeed)
        self.assertNotIn("BIP-85 child seed",app.choices())
        self.assertEqual(app.choices()[-1],"Sign message")
        h.keyboard = Keys(["back"])
        with patch("probe.wallet_ui.ButtonListScreen.display",autospec=True,return_value=1000) as menu:
            h.run("backup")
            self.assertEqual(len(menu.call_args.args[0].options["button_data"]),1)

    def test_invalid_and_cancel(self):
        for events in (["ok","back"],enter("abandon "*11+"about")+["5"]):
            h,_ = load(events)
            self.assertIsNone(h.storage.pending_seed)
            self.assertFalse(h.storage.seeds)
            self.assertFalse(h.storage.pending_mnemonic)

    def test_extension(self):
        h,_ = load()
        flow(h.app,"7",[*"  Public   TEST ", "ok","ok"])
        self.assertEqual(h.storage.seeds[0].passphrase,"public test")
        self.assertNotEqual(h.app.fingerprints[0],"4d09c771")

    def test_override(self):
        for sig,prefix in [("4","[4d09c771/0h]vpub"),("5","[4d09c771/1h]Vpub")]:
            h,_ = load()
            h.app.handle("4")
            h.set_value("script_types",["cus"])
            data, = decoded(flow(h.app,"7",[sig,"5","ok","ok","back"]))
            self.assertTrue(data.startswith(prefix))

    def test_address(self):
        h,_ = load()
        h.app.handle("4")
        data, = decoded(flow(h.app,"6",["4","4","back","back","back"]))
        self.assertEqual(data,"bcrt1qptq9u3l5mmwqg0lan4vq4yxlj6pewdgvs9aktc")

    def test_resume_explorer(self):
        h,images = session(["f","ok",*enter(PUBLIC),"4","4","4","back","back","back","back"],None)
        h.set_value("electrum_seeds","E")
        h.run("address_explorer")
        self.assertIn("bcrt1qptq9u3l5mmwqg0lan4vq4yxlj6pewdgvs9aktc",decoded(images))

    def test_resume_psbt(self):
        h,images = session(["7",*enter(WORDS),"4"]+["ok"]*7+["s"]+[None]*20+["back"],None)
        h.app.network = "M"
        h.set_value("electrum_seeds","E")
        with inject(PSBT_DATA):
            h.run("scan_qr")
        self.assertEqual(h.app.fingerprints,["a34e0b78"])
        qr = DecodeQR()
        for frame in decoded(images[-20:]):
            qr.add_data(frame)
            if qr.is_complete:
                break
        signed = qr.get_psbt()
        original = PSBT.from_string(PSBT_DATA)
        self.assertEqual(signed.tx.serialize(),original.tx.serialize())
        key,sig = next(iter(signed.inputs[0].partial_sigs.items()))
        self.assertIn(key,original.inputs[0].bip32_derivations)
        self.assertTrue(key.verify(Signature.parse(sig[:-1]),original.sighash(0)))

    def test_settings_menu(self):
        h,_ = session(["7","7","f","ok","back","back","back"],None)
        h.run("settings")
        self.assertIn("cus",h.get_value("script_types"))
        self.assertIn("Electrum seeds   Enabled",App().settings.review(PROFILE))

    def test_custom_path(self):
        for choices,choose in [(["nat","cus"],["5"]),(["cus"],[])]:
            app = example()
            app.settings.set_value("script_types",choices)
            images = flow(app,"7",["4",*choose,*"84h/0'/7h","ok","5","ok","ok","back"])
            data, = decoded(images)
            self.assertTrue(data.startswith("[73c5da0a/84'/0'/7']zpub"))
            actual = bip32.HDKey.from_string(data.split("]")[1])
            expected = app.storage.seeds[0].get_xpub("m/84h/0h/7h")
            self.assertEqual(actual.sec(),expected.sec())
            self.assertEqual(actual.chain_code,expected.chain_code)

    def test_keyboard_separators(self):
        from probe.device import actions
        from types import SimpleNamespace
        for code in (92,57,31,53,43):
            keys = actions([SimpleNamespace(type=1,value=1,code=c)
                            for c in (9,5,35,code,2,35,code,8,35)])
            if code == 92:
                self.assertEqual("".join(keys),"84h/1h/7h")
            app = example()
            app.network = "R"
            app.settings.set_value("script_types",["cus"])
            images = flow(app,"7",["4",*keys,"ok","5","ok","ok","back"])
            data, = decoded(images)
            self.assertTrue(data.startswith("[73c5da0a/84'/1'/7']vpub"))

    def test_invalid_path(self):
        for path in ("","0/","1//2","2147483648","2147483648h","00","1hh"):
            app = example()
            app.settings.set_value("script_types",["cus"])
            images = flow(app,"7",["4",*path,"ok","back","back"])
            self.assertEqual(app.page.name,"Seed options")
            self.assertFalse(decoded(images))
            self.assertEqual(len(images),4+len(path))
