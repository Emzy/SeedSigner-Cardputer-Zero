"""Public SeedQR examples through the copied views, LCD and simulated camera."""
import unittest
from unittest.mock import patch
from embit import bip39
import zxingcpp
from test_signing import session, synthetic_camera
from seedsigner.models.encode_qr import CompactSeedQrEncoder, SeedQrEncoder
from seedsigner.models.seed import Seed
from seedsigner.views import seed_views
from seedsigner.gui.screens.scan_screens import ScanScreen
from probe.app import App
from probe.device import scan_camera
import time


def example_seed(size, entropy=None, passphrase=""):
    entropy = entropy if entropy is not None else bytes(size)
    return Seed(bip39.mnemonic_from_bytes(entropy).split(),passphrase=passphrase)


def payload(seed,compact):
    encoder = CompactSeedQrEncoder if compact else SeedQrEncoder
    return encoder(mnemonic=seed.mnemonic_list).next_part()


def backup(seed,compact,extra,scans=()):
    host,images = session(["5","5" if compact else "4","ok","ok",*extra],seed)
    streams = [synthetic_camera([part]) for part in scans]
    with patch("seedsigner.gui.screens.scan_screens.camera",side_effect=streams):
        host.run(host.app.handle("4"))
    assert not host.back_stack and host.storage.seeds == [seed]
    assert host.app.page.name == "Seed options"
    return images


def check_backup(seed,compact):
    show = backup(seed,compact,["ok","5"])
    result = zxingcpp.read_barcode(show[3])
    expected = payload(seed,compact)
    assert result.bytes == (expected if compact else expected.encode())
    success = seed_views.SeedTranscribeSeedQRConfirmSuccessView
    with patch.object(success,"run",autospec=True,side_effect=success.run) as verified:
        images = backup(seed,compact,["c","x","ok","4","ok"],[result.bytes])
        verified.assert_called_once()
    return images


class BackupTests(unittest.TestCase):
    def test_roundtrip(self):
        for size in (16,32):
            for compact in (True,False):
                check_backup(example_seed(size),compact)

    def test_zoom_every_cell(self):
        # Read each zone's module centers from the rendered LCD. The last row
        # and column of a 29x29 template include one unused module.
        for size,compact,n in [(16,True,21),(32,True,25),(16,False,25),(32,False,29)]:
            seed = example_seed(size,bytes(range(size)))
            step = 7 if n==21 else 5
            width = (n+step-1)//step
            moves = []
            positions = [(0,0)]
            for row in range(width):
                if row:
                    moves.append("x")
                    positions.append((positions[-1][0],row))
                for _ in range(width-1):
                    moves.append("z" if row%2 else "c")
                    positions.append((positions[-1][0]+(-1 if row%2 else 1),row))
            images = backup(seed,compact,moves+["ok","5"])
            whole = images[3].convert("L")
            scale = 170//(n+8)
            start = (170-(n+8)*scale)//2 + 4*scale + scale//2
            offset = 5+(160-step*16)//2+8
            checked = 0
            for (zx,zy),frame in zip(positions,images[4:]):
                zoom = frame.convert("L")
                for y in range(step):
                    for x in range(step):
                        i,j = zx*step+x,zy*step+y
                        if i<n and j<n:
                            a = whole.getpixel((start+i*scale,start+j*scale))
                            b = zoom.getpixel((offset+x*16,offset+y*16))
                            self.assertEqual(a<128,b<128,(size,compact,i,j))
                            checked += 1
            self.assertEqual(checked,n*n)

    def test_wrong_invalid_retry(self):
        seed = example_seed(16)
        wrong = seed_views.SeedTranscribeSeedQRConfirmWrongSeedView
        invalid = seed_views.SeedTranscribeSeedQRConfirmInvalidQRView
        success = seed_views.SeedTranscribeSeedQRConfirmSuccessView
        scans = [payload(example_seed(32),True), "NOT-A-QR-BACKUP", "bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu",payload(seed,False)]
        with patch.object(wrong,"run",autospec=True,side_effect=wrong.run) as w, \
             patch.object(invalid,"run",autospec=True,side_effect=invalid.run) as i, \
             patch.object(success,"run",autospec=True,side_effect=success.run) as s:
            backup(seed,False,["ok","4","ok"]*4,scans)
            w.assert_called_once()
            self.assertEqual(i.call_count,2)
            s.assert_called_once()

    def test_cancel_scan(self):
        seed = example_seed(16)
        with patch.object(ScanScreen,"display",return_value=False), \
             patch.object(seed_views.SeedTranscribeSeedQRConfirmInvalidQRView,"run") as invalid:
            backup(seed,True,["ok","4","5"])
            invalid.assert_not_called()

    def test_decline_warning(self):
        host,_ = session(["5","4","back","back","back"],seed=example_seed(16))
        with patch.object(seed_views.SeedTranscribeSeedQRWholeQRView,"run") as show:
            host.run("backup")
            show.assert_not_called()

    def test_restore_raw_camera_bytes(self):
        for size in (16,32):
            for raw in [bytes(size), bytes(range(size)), b"1"*size]:
                seed = example_seed(size,raw)
                host,_ = session([],seed=None)
                with patch("probe.device.camera", return_value=synthetic_camera([raw])):
                    result = scan_camera(host.display,host.keyboard,time.monotonic()+10,seed=True)
                self.assertEqual(result,raw)
                host.app.seedqr(result)
                self.assertEqual(host.storage.pending_seed.mnemonic_list,seed.mnemonic_list)

    def test_compact_numeric_bytes(self):
        check_backup(example_seed(32,b"1"*32),True)

    def test_passphrase_is_separate(self):
        seed = example_seed(16,passphrase="TREZOR")
        images = check_backup(seed,True)
        app = App()
        app.seedqr(zxingcpp.read_barcode(images[3]).bytes)
        self.assertEqual(app.storage.pending_seed.mnemonic_list,seed.mnemonic_list)
        self.assertFalse(app.storage.pending_seed.has_passphrase)
        self.assertTrue(seed.has_passphrase)

    def test_words_still_available(self):
        host,images = session(["4","ok"]+["ok"]*6+["5"],seed=example_seed(32))
        host.run("backup")
        self.assertEqual(host.app.page.name,"Seed options")
        self.assertEqual(len(images),9)

    def test_timeout(self):
        host,_ = session(["5","4","ok","ok",None],seed=example_seed(16))
        with self.assertRaises(TimeoutError):
            host.run("backup")
        self.assertFalse(host.back_stack)
        self.assertFalse(host.confirming_backup)

    def test_public_lcd_grids_match_transcription_targets(self):
        from backup_demo import DEVICE_GRIDS
        from hashlib import sha256
        for (size, compact), expected in DEVICE_GRIDS.items():
            n = {(16,True):21,(16,False):25,(32,True):25,(32,False):29}[size,compact]
            image = backup(example_seed(size),compact,["ok","5"])[3].convert("L")
            scale = 170//(n+8)
            start = (170-(n+8)*scale)//2 + 4*scale + scale//2
            grid = bytes(image.getpixel((start+x*scale,start+y*scale)) < 128
                         for y in range(n) for x in range(n))
            self.assertEqual(sha256(grid).hexdigest(),expected)
