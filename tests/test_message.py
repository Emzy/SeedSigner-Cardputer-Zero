"""Public regtest message-signing request and BIP85 screen tests."""
from base64 import b64decode
import json
import unittest
from unittest.mock import patch

from embit import compact, hashes
from embit.util import secp256k1
from probe import message_ui, wallet_ui
from seedsigner.gui.screens.psbt_screens import CancelTransaction, UnsupportedTransaction
from seedsigner.models.encode_qr import SeedQrEncoder
from test_signing import session, synthetic_camera, inject
from test_wallet import example, decoded

PATH = "m/84h/1h/0h/0/0"
MESSAGE = "SeedSigner Lab public test"
REQUEST = f"signmessage {PATH} ascii:{MESSAGE}"


def public_seed():
    return example().storage.seeds[0]


def check_signature(result):
    sig = b64decode(result,validate=True)
    assert len(sig)==65 and 31<=sig[0]<=34
    msg = MESSAGE.encode()
    digest = hashes.double_sha256(b"\x18Bitcoin Signed Message:\n"+compact.to_bytes(len(msg))+msg)
    recoverable = secp256k1.ecdsa_recoverable_signature_parse_compact(sig[1:],sig[0]-31)
    expected = public_seed().get_xpub(wallet_path=PATH).key.sec()
    assert secp256k1.ec_pubkey_serialize(secp256k1.ecdsa_recover(recoverable,digest)) == expected
    return expected,digest


def sign_demo():
    host,images = session(["ok","ok","s","back"],seed=public_seed())
    with patch("seedsigner.gui.screens.scan_screens.camera",return_value=synthetic_camera([REQUEST])):
        host.run("sign_message")
    assert host.keyboard.flushed and host.app.page.name == "Home"
    assert host.sign_message_data is None and not host.back_stack
    [signed] = decoded(images[-1:])
    check_signature(signed)
    return signed,images


def child(length="4",index="0",seed=None):
    count = 3 if length=="4" else 6
    host,images = session([length,*index,"ok","ok"]+["ok"]*count+["5"],seed=seed or public_seed())
    words = []
    original = wallet_ui.SeedWordsScreen.display
    def capture(screen):
        words.extend(screen.options["words"])
        return original(screen)
    with patch.object(wallet_ui.SeedWordsScreen,"display",capture):
        host.run("bip85")
    assert len(host.storage.seeds)==1 and host.app.page.name=="Seed options"
    return words,images


class ChildTests(unittest.TestCase):
    def test_shortcuts(self):
        host,_ = session([],seed=public_seed())
        self.assertEqual(host.app.handle("8"),"seed_psbt")
        host.app.handle("f")
        self.assertEqual(host.app.handle("4"),"bip85")
        self.assertEqual(host.app.handle("5"),"sign_message")

    def test_child_pages(self):
        words,_ = child()
        self.assertEqual(" ".join(words),"prosper short ramp prepare exchange stove life snack client enough purpose fold")
        for index in ("1000","2147483647"):
            words,_ = child("5",index)
            self.assertEqual(len(words),24)
            self.assertEqual(" ".join(words),public_seed().get_bip85_child_mnemonic(int(index),24))

    def test_child_passphrase(self):
        seed=public_seed()
        seed.set_passphrase("TREZOR")
        words,_ = child(seed=seed)
        self.assertNotEqual(words,child()[0])
        self.assertEqual(words,seed.get_bip85_child_mnemonic(0,12).split())

    def test_retry_invalid_and_cancel(self):
        host,_ = session(["4",*"2147483648","ok","ok","back","back"],seed=public_seed())
        with patch.object(type(host.storage.seeds[0]),"get_bip85_child_mnemonic") as derive:
            host.run("bip85")
            derive.assert_not_called()
        self.assertFalse(host.back_stack)

    def test_child_quiz(self):
        host,_ = session(["4","ok"]+["ok"]*4+["4","ok"],seed=public_seed())
        expected=host.storage.seeds[0].get_bip85_child_mnemonic(0,12).split()
        checked=set()
        original=wallet_ui.ButtonListScreen.display
        def answer(screen):
            title=screen.options["title"]
            if not title.startswith("Verify Word #"):
                return original(screen)
            pos=int(title.split("#")[1])-1
            checked.add(pos)
            return next(i for i,b in enumerate(screen.options["button_data"]) if b.button_label==expected[pos])
        with patch.object(wallet_ui.ButtonListScreen,"display",answer):
            host.run("bip85")
        self.assertEqual(len(checked),12)
        self.assertEqual(host.app.page.name,"Seed options")


class MessageTests(unittest.TestCase):
    def test_signed_qr(self):
        sign_demo()

    def test_scan_first(self):
        for seed in (None,public_seed()):
            host,images=session(["4"]+([] if seed else ["4"])+["ok","ok","s","back"],seed=seed)
            data = SeedQrEncoder(mnemonic=public_seed().mnemonic_list).next_part()
            with inject(REQUEST),patch("probe.transaction.scan_camera",return_value=data):
                host.run("psbt")
            check_signature(decoded(images)[-1])

    def test_reject_network_and_custom(self):
        for path in ["m/84h/0h/0h/0/0","m/99h/0/0"]:
            host,_=session([],seed=public_seed())
            with inject(REQUEST.replace(PATH,path)),patch("seedsigner.helpers.embit_utils.sign_message") as sign:
                with self.assertRaises(UnsupportedTransaction):
                    host.run("sign_message")
                sign.assert_not_called()
            self.assertIsNone(host.sign_message_data)

    def test_no_truncated_request(self):
        host,_=session([],seed=public_seed())
        stream=synthetic_camera([REQUEST+" ascii:more"])
        with patch("seedsigner.gui.screens.scan_screens.camera",return_value=stream), \
             patch("seedsigner.helpers.embit_utils.sign_message") as sign:
            with self.assertRaises(UnsupportedTransaction):
                host.run("sign_message")
            sign.assert_not_called()

    def test_no_implicit_approval(self):
        for keys,error in [(["ok","ok","ok","q"],CancelTransaction),(["ok","ok",None],TimeoutError)]:
            host,_=session(keys,seed=public_seed())
            with inject(REQUEST),patch("seedsigner.helpers.embit_utils.sign_message") as sign:
                with self.assertRaises(error):
                    host.run("sign_message")
                sign.assert_not_called()
            self.assertIsNone(host.sign_message_data)

    def test_multipage_review_back(self):
        msg="  leading  spaces\n"+("W"*360)+"\tend  "
        host,_=session(["ok"]*30,seed=public_seed())
        captured=[]
        def go_back(screen):
            pages=host.sign_message_data["paged_message"]
            captured.append(pages)
            host.keyboard.events=iter(["back"]*len(pages))
            return message_ui.BACK
        with inject(REQUEST.replace(MESSAGE,msg)),patch.object(message_ui.SeedSignMessageConfirmAddressScreen,"display",go_back), \
             patch("seedsigner.helpers.embit_utils.sign_message") as sign:
            host.run("sign_message")
            sign.assert_not_called()
        self.assertGreater(len(captured[0]),1)
        self.assertEqual(json.loads("".join(row for page in captured[0] for row in page)),msg)
        self.assertIsNone(host.sign_message_data)
