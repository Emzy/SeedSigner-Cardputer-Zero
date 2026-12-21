import unittest
from unittest.mock import patch
from types import SimpleNamespace
from probe.app import App, key_name, render, run
from probe.device import Keyboard
from seedsigner.models.seed import Seed

TWELVE = ["abandon"]*11 + ["about"]
TWENTY_FOUR = ["abandon"]*23 + ["art"]


class SeedsTests(unittest.TestCase):
    def setUp(self):
        self.app = App()
        self.press("5", "4")

    def press(self, *keys):
        result = None
        for key in keys:
            result = self.app.handle(key)
        return result

    def test_manual_prefix_and_duplicates(self):
        self.press("5")
        for _ in range(11):
            self.press(*"aban", "ok")
        self.press(*"abou", "ok")
        self.assertEqual(self.app.pending_fp, "73c5da0a")
        self.press("4", "back", "5", "7", "4", "4")
        self.assertEqual(self.app.storage.num_seeds(), 1)
        self.assertEqual(self.app.storage.seeds[0].mnemonic_list, TWELVE)
        self.assertEqual(self.app.fingerprints, ["73c5da0a"])

    def test_checksum_retry(self):
        self.press("5")
        for _ in range(12):
            self.press("a","ok")
        self.assertEqual(self.app.page.name, "Invalid checksum")
        self.assertIsNone(self.app.storage.pending_seed)
        self.press("4", *"about", "ok", "4")
        self.assertEqual(self.app.fingerprints, ["73c5da0a"])

    def test_edit_unknown_and_cancel(self):
        self.press("6", *"zzzz", "ok")
        self.assertEqual(self.app.position, 0)
        self.press(*(["delete"]*4), "a", "ok", "delete")
        self.assertEqual(self.app.prefix, "abandon")
        self.press("back")
        self.assertEqual(self.app.storage.pending_mnemonic, [])
        self.assertEqual(self.app.page.name, "Load a Seed")

    def test_examples_review_and_discard(self):
        self.press("7", "4", "4", "back", "5", "7", "5", "5", "5", "5", "5")
        self.assertEqual(self.app.page.index, 3)
        self.press("5", "4")
        self.assertEqual(self.app.storage.num_seeds(), 2)
        self.assertEqual(self.app.storage.seeds[1].mnemonic_list, TWENTY_FOUR)
        self.assertEqual(self.press("4"), "backup")
        self.assertEqual(self.app.page.name, "Seed options")
        self.assertEqual(render(self.app).size, (320, 170))
        self.press("5", "4")
        self.assertEqual(self.app.storage.num_seeds(), 2)
        self.press("5", "5")
        self.assertEqual(self.app.fingerprints, ["73c5da0a"])
        self.assertEqual(self.app.page.name, "In-Memory Seeds")

    def test_seedqr(self):
        for bad in ["0000"*12, "2048"*12, "0000"*15, "A"*48, "１"*48]:
            self.app.seedqr(bad)
            self.assertEqual(self.app.page.name, "SeedQR error")
            self.press("back")
        self.app.seedqr("0000"*11+"0003")
        self.assertEqual(self.app.pending_fp, "73c5da0a")
        self.press("back")
        self.assertIsNone(self.app.storage.pending_seed)
        self.app.seedqr("0000"*23+"0102")
        self.assertEqual(self.app.storage.pending_seed.mnemonic_list, TWENTY_FOUR)

    def test_clear_and_exit(self):
        self.press("7","4","4","back","back","back")
        self.assertEqual(self.app.page.name, "Exit app?")
        self.press("4","7","5","5")
        self.assertFalse(self.app.storage.seeds)
        self.assertEqual(self.press("back"), "exit")

    def test_timeout_and_release(self):
        app = self.app
        self.press("7","4","4")
        with patch("probe.app.App", return_value=app), patch.object(Keyboard, "next", side_effect=[None, "back"]):
            run(SimpleNamespace(show=lambda image: None), None)
        self.assertFalse(app.storage.seeds)
        self.assertIsNone(app.storage.pending_seed)
        keys = SimpleNamespace(read=lambda: [SimpleNamespace(type=1,value=0,code=28)])
        with patch("probe.device.select.select", side_effect=[([keys],[],[]),([],[],[])] ) as wait:
            self.assertIsNone(Keyboard(keys).next(10))
            self.assertEqual(wait.call_count, 2)

    def test_keymap_and_selection(self):
        self.assertEqual([key_name(k) for k in (16,30,44,28,14,1)], ["q","a","z","ok","delete","back"])
        self.press("next","ok","a","next","ok")
        self.assertEqual(self.app.storage.pending_mnemonic[0], "ability")

    def test_bip39_vector(self):
        self.assertEqual(Seed(TWELVE, passphrase="TREZOR").seed_bytes.hex(),
                         "c55257c360c07c72029aebc1b53c05ed0362ada38ead3e3e9efa3708e5349553"
                         "1f09a6987599d18264c1e1c92f2cf141630c7a3c4ab7c81b2f001698e7463b04")

    def test_numeric_camera_targets(self):
        import zxingcpp
        from PIL import Image
        for expected in [TWELVE, TWENTY_FOUR]:
            with Image.open(f"build/public-seedqr-{len(expected)}.png") as image:
                result = zxingcpp.read_barcode(image)
                self.app.seedqr(result.text)
            self.assertEqual(self.app.storage.pending_seed.mnemonic_list, expected)
            self.press("back")

    def test_home_directions_stay_on_axis(self):
        app = App()
        for code, expected in [(46,1), (45,3), (44,2), (32,2), (33,0), (44,1), (46,0), (33,2), (45,0)]:
            app.handle(key_name(code))
            self.assertEqual(app.page.index, expected)
        app.handle("c")
        app.handle("ok")
        self.assertEqual(app.page.name, "Test seeds only")

    def test_menu_keys_are_letters_in_mnemonics(self):
        for key, expected in [("x",1), ("c",2), ("d",2), ("f",1), ("z",0)]:
            self.press(key)
            self.assertEqual(self.app.page.index, expected)
        self.press("5", *"zxcfd")
        self.assertEqual(self.app.prefix, "zxcfd")
