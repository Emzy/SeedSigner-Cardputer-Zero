"""Public SettingsQR fixtures and CardputerZero screen integration."""
import unittest
from unittest.mock import patch

import zxingcpp
from probe.app import App
from seedsigner.controller import active
from seedsigner.gui.screens.psbt_screens import AmountScreen
from test_signing import session, synthetic_camera, Keys
from test_backup import example_seed, payload

PROFILE = ("settings::v1 name=Cardputer_Test network=R qr_density=H denom=sats "
           "scripts=nat,nes,leg,tr bip85=E message_signing=E xpub_qr=urca,sta,spl")


def scan_profile(events, profile=PROFILE):
    host, frames = session(events, None)
    host.app.network = "M"
    with patch("seedsigner.gui.screens.scan_screens.camera", return_value=synthetic_camera([profile])):
        host.run(host.app.handle("4"))
    return host, frames


class SettingsTests(unittest.TestCase):
    def test_menu(self):
        host, frames = session(["7","4","5","back","5","4","back","back","back"], None)
        host.run(host.app.handle("7"))
        self.assertEqual(host.app.network,"T")
        self.assertEqual(host.get_value("qr_density"),"L")
        self.assertEqual(host.app.page.name,"Home")
        self.assertTrue(all(i.size == (320,170) for i in frames))
        host.app.reset()
        self.assertEqual(host.app.network,"T")
        self.assertEqual(App().network,"M")

    def test_device_controls(self):
        host, _ = session(["8"], None)
        host.run(host.app.handle("7"))
        host.app.handle("4")
        self.assertEqual(host.app.timeout,300)

    def test_menu_misc(self):
        for events in (["4","back"],["5","ok"],["f","ok","ok"],["7","f","ok","4","ok","back","back"]):
            host, _ = session(events+["back"],None)
            host.run("settings")
            self.assertEqual(host.app.page.name,"Home")

    def test_multiselect_requires_a_choice(self):
        host, _ = session(["7","6","4","5","back","ok","5","back","back","back"],None)
        host.run("settings")
        self.assertEqual(host.get_value("sig_types"),["ms"])

    def test_timeout_during_multiselect(self):
        host, _ = session(["7","6","4","5",None],None)
        with self.assertRaises(TimeoutError):
            host.run("settings")
        self.assertTrue(host.get_value("sig_types"))

    def test_profile(self):
        host,_ = scan_profile(["ok","5","ok"])
        self.assertEqual(host.app.network,"R")
        self.assertEqual(host.get_value("qr_density"),"H")
        self.assertEqual(host.app.page.name,"Home")

    def test_cancel_and_invalid(self):
        for keys in (["back"],["ok","ok"],["ok","back"]):
            host,_ = scan_profile(keys)
            self.assertEqual(host.app.network,"M")
        for data in ("v1","v2 network=R","v1 network=R,T","v1 network=R sigs=bad",
                     "v1 scripts=unknown","v1 missing","v1 sigs=ss,ss","v1 name=Test"):
            host,_ = scan_profile(["ok"],"settings::"+data)
            self.assertEqual(host.app.network,"M")
            self.assertEqual(host.get_value("message_signing"),"E")

    def test_upstream_resets_and_session_only(self):
        app = App()
        with patch("os.remove") as remove, patch("builtins.open") as opened:
            app.settings.update({"persistent_settings":"E","network":"T"})
            app.settings.update({"network":"R"})
            opened.assert_not_called()
            remove.assert_not_called()
        self.assertEqual(app.settings.get_value("persistent_settings"),"D")
        self.assertEqual(app.settings.get_value("message_signing"),"D")
        self.assertEqual(app.settings.get_value("bip85_child_seeds"),"D")

    def test_required_passphrase(self):
        app = App()
        app.settings.set_value("passphrase","R")
        for key in "5474":
            app.handle(key)
        self.assertEqual(app.handle("4"),"passphrase")
        self.assertFalse(app.storage.seeds)

    def test_standard_only_24(self):
        seed = example_seed(32)
        host, frames = session(["5","ok","ok","ok","5"],seed)
        host.set_value("compact_seedqr","D")
        host.run("backup")
        self.assertEqual(zxingcpp.read_barcode(frames[2]).bytes,payload(seed,False).encode())

    def test_denomination(self):
        host,_ = session([],None)
        token = active.set(host)
        try:
            view = AmountScreen()
            host.set_value("denomination","thr")
            self.assertEqual(view.amount(999999),"999,999 sats")
            self.assertEqual(view.amount(1000001),"0.01000001 BTC")
            host.set_value("denomination","hyb")
            self.assertEqual(view.amount(1000001),"0.01 BTC | 1 sats")
        finally:
            active.reset(token)
