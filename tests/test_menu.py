"""Drive the launcher's real SeedSigner navigation loop using public fixtures."""
from contextlib import ExitStack
from unittest.mock import patch
import unittest

from probe.navigation import MenuController, active, ExitApp, run_menu
from seedsigner.views import view
from seedsigner.gui.screens.scan_screens import ScanScreen
from test_signing import session, T, inject, synthetic_camera
from test_message import REQUEST, public_seed, check_signature
from test_paths import enter, PUBLIC as ELECTRUM
from test_wallet import decoded
from test_backup import payload

EXAMPLE = ["5","8","4","4"]


def navigate(keys, data=None, setup=None, allow_error=False):
    base,images = session(keys,None)
    host = MenuController(base.app,base.display,base.keyboard)
    if setup:
        setup(host)
    trace = []
    step = host.run_destination

    def capture(dest):
        trace.append(dest.View_cls.__name__)
        if not allow_error and dest.View_cls == view.UnhandledExceptionView:
            raise AssertionError(trace)
        if len(trace)>100:
            raise AssertionError("Navigation did not settle")
        return step(dest)

    host.run_destination = capture
    token = active.set(host)
    try:
        with ExitStack() as stack:
            if data is not None:
                stack.enter_context(inject(data))
            try:
                host.navigate()
            except (StopIteration,ExitApp):
                pass
    finally:
        active.reset(token)
    return host,trace,images


class MenuTests(unittest.TestCase):
    def test_create_and_back(self):
        _,trace,_ = navigate(["5","7","back","back"])
        self.assertEqual(trace,["MainMenuView","SeedsMenuView","LoadSeedView","ToolsMenuView","LoadSeedView","MainMenuView"])

    def test_seed_list_and_discard(self):
        host,trace,_ = navigate(EXAMPLE+["back","5","4","f","ok","4","f","ok","5"])
        self.assertEqual(trace.count("SeedDiscardView"),2)
        self.assertFalse(host.storage.seeds)
        self.assertFalse(host.back_stack)

    def test_manual(self):
        host,trace,_ = navigate(["5","5",*enter(" ".join(public_seed().mnemonic_list))[1:],"4"])
        self.assertEqual(trace.count("SeedMnemonicEntryView"),12)
        self.assertEqual(host.storage.seeds,[public_seed()])

    def test_required(self):
        host,trace,_ = navigate(["5","8","4","4","a","ok","ok"],
                                setup=lambda h:h.set_value("passphrase","R"))
        self.assertEqual(host.storage.seeds[0].passphrase,"a")
        self.assertIn("SeedReviewPassphraseView",trace)

    def test_invalid_mnemonic(self):
        h,trace,_ = navigate(["5","5",*enter("abandon "*12)[1:],"5"])
        self.assertIn("SeedMnemonicInvalidView",trace)
        self.assertFalse(h.storage.pending_mnemonic)
        self.assertFalse(h.storage.seeds)

    def test_electrum(self):
        h,trace,_ = navigate(["5","7",*enter(ELECTRUM),"4"],setup=lambda h:h.set_value("electrum_seeds","E"))
        self.assertEqual(h.storage.seeds[0].get_fingerprint(),"4d09c771")

    def test_pending_discard(self):
        h,trace,_ = navigate(["5","8","4","back","5"])
        self.assertIsNone(h.storage.pending_seed)
        self.assertEqual(trace[-2:],["SeedDiscardView","MainMenuView"])

    def test_backup(self):
        _,trace,images = navigate(EXAMPLE+["7","5","4","ok","ok","ok","5"])
        self.assertEqual(trace[-1],"SeedOptionsView")
        self.assertIn(payload(public_seed(),False),decoded(images))

    def test_xpub(self):
        _,trace,images = navigate(EXAMPLE+["5","4","4","5","ok","ok","back"])
        self.assertEqual(trace[-1],"MainMenuView")
        self.assertTrue(decoded(images)[0].startswith("[73c5da0a/84'/1'/0']vpub"))

    def test_message(self):
        _,trace,images = navigate(EXAMPLE+["x"]*4+["ok","ok","ok","s","back"],REQUEST)
        check_signature(decoded(images)[-1])

    def test_signing(self):
        with patch("seedsigner.gui.screens.scan_screens.camera",side_effect=synthetic_camera):
            h,trace,_ = navigate(["4","4"]+["ok"]*6+["s"]+[None]*4+["back"],
                                 setup=lambda h:h.storage.seeds.append(T.two_input_seed))
        self.assertIn("PSBTSignedQRDisplayView",trace)
        self.assertIsNone(h.psbt)

    def test_disabled_setting(self):
        h,trace,_ = navigate(["4","4","4","back","back","back"],REQUEST,
                             setup=lambda h:h.set_value("message_signing","D"))
        self.assertIn("OptionDisabledView",trace)
        self.assertEqual(h.get_value("message_signing"),"E")

    def test_network_mismatch(self):
        h,trace,_ = navigate(["4","ok","6","back","back","back"],REQUEST,
                             setup=lambda h:setattr(h.app,"network","M"))
        self.assertIn("NetworkMismatchErrorView",trace)
        self.assertEqual(h.app.network,"R")

    def test_camera(self):
        with patch.object(ScanScreen,"display",side_effect=OSError("camera")):
            _,trace,_ = navigate(["4","ok"])
        self.assertEqual(trace[-2:],["CameraConnectionErrorView","MainMenuView"])

    def test_private_error(self):
        with patch.object(ScanScreen,"display",side_effect=RuntimeError("test-sensitive-payload")), \
             patch.object(view.UnhandledExceptionView,"run",autospec=True,
                          return_value=view.Destination(view.MainMenuView)) as error:
            _,trace,_ = navigate(["4"],allow_error=True)
        self.assertNotIn("test-sensitive-payload",str(error.call_args.args[0].error))

    def test_wrong_qr(self):
        host,trace,_ = navigate(["5","4","ok"],REQUEST)
        self.assertEqual(trace[-2:],["ErrorView","LoadSeedView"])
        self.assertFalse(host.storage.seeds)

    def test_generation(self):
        h,trace,_ = navigate(["6","5","4",*"123456"*8,"1","2","ok","ok","ok","ok","5","4"])
        self.assertIn("SeedFinalizeView",trace)
        self.assertEqual(len(h.storage.seeds),1)

    def test_settings_profile(self):
        from test_settings import PROFILE
        h,trace,_ = navigate(["4","ok","5","ok"],PROFILE,lambda h:setattr(h.app,"network","M"))
        self.assertEqual(h.app.network,"R")
        self.assertEqual(trace[-1],"MainMenuView")

    def test_device_controls(self):
        h,trace,_ = navigate(EXAMPLE+["back","7","8","5","5"])
        self.assertFalse(h.storage.seeds)
        self.assertEqual(trace[-1],"MainMenuView")

    def test_timeout_and_exit(self):
        h,images = session(EXAMPLE+[None,"back"],None)
        run_menu(h.app,h.display,h.keyboard)
        self.assertFalse(h.app.storage.seeds)
        self.assertIsNone(h.app.storage.pending_seed)

    def test_app_restart(self):
        h,trace,_ = navigate(EXAMPLE+["back","8","4"])
        self.assertEqual(trace[-3:],["PowerOptionsView","RestartView","MainMenuView"])
        self.assertFalse(h.storage.seeds)
