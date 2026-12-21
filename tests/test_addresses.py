"""Public SeedSigner fixtures through the address views and CardputerZero screens."""
import time
import unittest
from unittest.mock import patch
from test_signing import T, session, synthetic_camera, inject, Keys
from test_wallet import decoded, example
from test_multisig import DESCRIPTOR
from probe import wallet_ui
from seedsigner.views.seed_views import SeedAddressVerificationView
from seedsigner.gui.screens.psbt_screens import UnsupportedTransaction

RECEIVE = "bcrt1q2m7q8t4twxut334ekdf9cst3yysp479wptghatgg3umfy5x3gz9qy89a8c"
CHANGE = "bcrt1qw5tcpws5thg29zdg30wvl7pyz9j33heredn5aqgx2scn2g8twnds5te02c"
NEXT = "bcrt1q2grah54cm5w9q7vayzar2ccx97gcqd6dgpn2ghqkflzey0kjff6shwk5pj"
SINGLE = "bcrt1q4e9q5taxnsvc6m0uxv6h75mkzvnkxeqk6l90u2"


class SearchKeys(Keys):
    def __init__(self, events, polls=()):
        super().__init__(events)
        self.polls = iter(polls)

    def next(self, timeout):
        if 0 < timeout <= .15:
            time.sleep(timeout)
            return next(self.polls,None)
        return super().next(timeout)


def verify(address, descriptor=DESCRIPTOR, *, seed=None, polls=(), timeout=12, events=None):
    if events is None:
        events = (["5"] if address.startswith("2") else []) + (["4","ok"] if descriptor else ["4"]) + ["ok"]
    host,images = session([],seed=seed)
    host.keyboard = SearchKeys(events,polls)
    host.app.timeout = timeout
    streams = [synthetic_camera([part]) for part in (address,descriptor) if part]
    results = []
    screen = wallet_ui.SeedAddressVerificationSuccessScreen
    display = screen.display
    def capture(self):
        results.append(self.options)
        return display(self)
    with patch("seedsigner.gui.screens.scan_screens.camera",side_effect=streams),patch.object(screen,"display",capture):
        host.run("verify_address")
    assert host.unverified_address is None and host.multisig_wallet_descriptor is None
    return results,images


def explore():
    events = ["5","ok","4","x","x","x","x","5","back","f","f","f","f","f","f","ok",
              "x","x","x","x","4","back","back","back","5","x","x","x","x","4","back",
              "back","back","back","back"]
    host,images = session(events,seed=None)
    with inject(DESCRIPTOR):
        host.run("address_explorer")
    assert host.multisig_wallet_descriptor is None and host.address_explorer_data is None
    return images


class AddressTests(unittest.TestCase):
    def test_tools(self):
        host,_ = session([],seed=None)
        app = host.app
        app.handle("6")
        app.handle("f")
        self.assertEqual(app.handle("4"),"address_explorer")
        self.assertEqual(app.handle("5"),"verify_address")

    def test_explorer(self):
        self.assertEqual(decoded(explore()),[RECEIVE,NEXT,CHANGE])

    def test_native(self):
        for addr,index,change in [(RECEIVE,5,False),(CHANGE,4,True)]:
            results,_ = verify(addr)
            self.assertEqual(results,[dict(address=addr,verified_index=index,verified_index_is_change=change)])

    def test_p2sh(self):
        for addr,descriptor in [("2My18Z1FdSqtcXEg2BXr1jfkKRMngVzRqFm",T.MULTISIG_NESTED_SEGWIT_DESCRIPTOR),
                                ("2Mt6NeEfwY1Ca4NfG629KpBaiuPNwjuwZn5",T.MULTISIG_LEGACY_P2SH_DESCRIPTOR)]:
            results,_ = verify(addr,descriptor)
            self.assertEqual(results,[dict(address=addr,verified_index=5,verified_index_is_change=False)])

    def test_single(self):
        results,_ = verify(SINGLE,None,seed=example().storage.seeds[0])
        self.assertEqual(results[0]["verified_index"],6)

    def test_skip_cancel_wrong_wallet(self):
        worker = SeedAddressVerificationView.BruteForceAddressVerificationThread
        with patch.object(worker,"stop",autospec=True,side_effect=worker.stop) as stop:
            results,_ = verify(RECEIVE,T.MULTISIG_NESTED_SEGWIT_DESCRIPTOR,polls=["4","5"])
            self.assertEqual(results,[])
            self.assertFalse(stop.call_args.args[0].is_alive())

    def test_reject_descriptor_as_address(self):
        host,_ = session([],seed=None)
        with inject(DESCRIPTOR),self.assertRaises(UnsupportedTransaction):
            host.run("verify_address")

    def test_timeout_stops_worker(self):
        worker = SeedAddressVerificationView.BruteForceAddressVerificationThread
        host,_ = session([],seed=None)
        host.keyboard = SearchKeys(["4","ok"])
        host.app.timeout = .25
        scans = iter([RECEIVE, T.MULTISIG_NESTED_SEGWIT_DESCRIPTOR])
        from test_signing import ScanScreen
        def feed(screen):
            screen.options["decoder"].add_data(next(scans))
        with patch.object(ScanScreen,"display",feed), patch.object(worker,"stop",autospec=True,side_effect=worker.stop) as stop:
            with self.assertRaises(TimeoutError):
                host.run("verify_address")
            self.assertFalse(stop.call_args.args[0].is_alive())
        self.assertIsNone(host.unverified_address)
        self.assertIsNone(host.multisig_wallet_descriptor)

    def test_load_seed_during_verification(self):
        from seedsigner.models.encode_qr import SeedQrEncoder
        data = SeedQrEncoder(mnemonic=example().storage.seeds[0].mnemonic_list).next_part()
        with patch("probe.transaction.scan_camera",return_value=data):
            results,_ = verify(SINGLE,None,events=["4","4","ok"])
        self.assertEqual(results[0]["verified_index"],6)

    def test_source_seed(self):
        host,images = session(["4","4","4","4","back","back","back","back","back"],seed=example().storage.seeds[0])
        host.run("address_explorer")
        self.assertEqual(len(decoded(images)),1)

    def test_return_to_descriptor(self):
        host,_ = session(["5","ok","back","ok","back","back","back"],seed=None)
        with inject(DESCRIPTOR):
            host.run("address_explorer")
        self.assertIsNone(next(host.keyboard.events,None))
