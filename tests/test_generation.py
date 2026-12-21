"""Public SeedSigner vectors and synthetic camera data only."""
import unittest
from contextlib import contextmanager
from unittest.mock import patch
from embit import bip39
from test_signing import session, Keys
from seedsigner.helpers import mnemonic_generation
from seedsigner.gui.screens.tools_screens import ToolsImageEntropyLivePreviewScreen
from probe.seed_ui import run_generation


def setup(keys):
    host,images = session(keys,seed=None)
    for key in ("6","f","7"):
        host.app.handle(key)
    assert host.app.page.name == "Seed tools"
    return host,images


def run_tool(shortcut,events):
    host,images = setup(events)
    host.run(host.app.handle(shortcut))
    return host,images


class CameraKeys(Keys):
    def __init__(self, events, preview):
        super().__init__(events)
        self.preview = iter(preview)

    def next(self, timeout):
        return next(self.preview) if timeout == 0 else super().next(timeout)


class SyntheticStream:
    """YUV420 frames with a flat first frame and a duplicate second frame."""
    def __init__(self,resolution):
        self.w,self.h = resolution
        self.n = 0

    def read(self,size):
        pixels = self.w*self.h
        assert size == pixels*3//2
        n = max(0,self.n-1) if self.n != 1 else 1
        self.n += 1
        y = bytes([n % 256])*(pixels//2) + bytes(pixels//2)
        return y + bytes([128])*(pixels//2)


def capture(length="4",reshoot=False):
    counts = []
    @contextmanager
    def stream(resolution,framerate):
        cam = SyntheticStream(resolution)
        try:
            yield cam
        finally:
            counts.append((resolution,cam.n))
    host,images = setup([])
    # Early Enter cannot trigger capture. The first 52 frames contain 50 distinct
    # non-flat frames. Only a separate press on the next frame may proceed.
    preview = ["ok"]+[None]*50+["ok","ok"]
    events = (["back"] if reshoot else []) + ["ok",length,"ok"]+["ok"]*(3 if length=="4" else 6)+["5"]
    host.keyboard = CameraKeys(events,preview*(2 if reshoot else 1))
    with patch("seedsigner.hardware.camera.camera",stream), \
         patch("probe.device.select.select",return_value=([1],[],[])), \
         patch.object(mnemonic_generation,"generate_mnemonic_from_bytes",
                      wraps=mnemonic_generation.generate_mnemonic_from_bytes) as generate:
        host.run(host.app.handle("4"))
        assert generate.call_count == 1
        assert len(generate.call_args.args[0]) == (16 if length=="4" else 32)
    assert counts == [((320,320),53),((640,640),4)]*(2 if reshoot else 1)
    assert host.image_entropy_preview_frames is host.image_entropy_final_image is host.camera is None
    return host, images


class GenerationTests(unittest.TestCase):
    def test_dice_12_edit_and_ignore_invalid(self):
        rolls = "123456"*8+"12"
        host,_ = run_tool("5",["4","0","7","a","6","delete"]+list(rolls)+["ok"]*4+["5"])
        self.assertEqual(host.app.page.name,"Finalize")
        self.assertEqual(" ".join(host.storage.pending_seed.mnemonic_list),
            "unveil nice picture region tragic fault cream strike tourist control recipe tourist")
        host.app.handle("4")
        self.assertEqual(host.app.page.name,"Seed options")

    def test_dice_24(self):
        host,_ = run_tool("5",["5"]+list("2"*45+"5"*54)+["ok"]*7+["5"])
        self.assertEqual(" ".join(host.storage.pending_seed.mnemonic_list),
            "garden uphold level clog sword globe armor issue two cute scorpion improve verb artwork blind tail raw butter combine move produce foil feature wave")
        host.app.handle("back")
        self.assertEqual(host.app.page.name,"Seed tools")
        self.assertIsNone(host.storage.pending_seed)

    def test_cancel_and_timeout(self):
        for events in (["4","1","back","back"],["4"]+["1"]*50+["back"]):
            host,_ = run_tool("5",events)
            self.assertIsNone(host.storage.pending_seed)
        host,_ = setup(["4","a","ok",None])
        with self.assertRaises(TimeoutError):
            host.run("final_word")
        self.assertEqual(host.storage.pending_mnemonic,[])

    def test_final_word(self):
        for length,count,end in [("4",12,"about"),("5",24,"art")]:
            for choice in [["6"],["4"]+["0"]*(7 if count==12 else 3),["5","a","ok"]]:
                host,_ = run_tool("6",[length]+["a","ok"]*(count-1)+choice+["ok","4"])
                self.assertEqual(host.storage.pending_seed.mnemonic_list,["abandon"]*(count-1)+[end])
                self.assertEqual(host.storage.pending_mnemonic,[])

    def test_nonzero_bits_and_word(self):
        for choice in [["4"]+["1"]*7,["5","z","o","o","ok"]]:
            host,_ = run_tool("6",["4"]+["a","ok"]*11+choice+["ok","4"])
            words = host.storage.pending_seed.mnemonic_list
            self.assertNotEqual(words[-1],"about")
            self.assertTrue(bip39.mnemonic_is_valid(" ".join(words)))

    def test_discard(self):
        host,_ = run_tool("6",["4"]+["a","ok"]*11+["6","ok","5","5"])
        self.assertEqual(host.storage.pending_mnemonic,[])
        self.assertIsNone(host.storage.pending_seed)
        self.assertFalse(host.storage.seeds)

    def test_camera_and_reshoot(self):
        for length,count in [("4",12),("5",24)]:
            host,_ = capture(length,reshoot=count==12)
            words = host.storage.pending_seed.mnemonic_list
            self.assertEqual(len(words),count)
            self.assertTrue(bip39.mnemonic_is_valid(" ".join(words)))

    def test_incomplete_pool(self):
        host,_ = setup([])
        with patch("seedsigner.hardware.camera.Camera.get_instance"), \
             patch.object(ToolsImageEntropyLivePreviewScreen,"display",return_value=[None]*49), \
             patch.object(mnemonic_generation,"generate_mnemonic_from_bytes") as generate:
            with self.assertRaisesRegex(Exception,"Expected 50"):
                host.run("camera_seed")
            generate.assert_not_called()
        self.assertIsNone(host.storage.pending_seed)

    def test_camera_failure(self):
        host,_ = setup(["ok"])
        @contextmanager
        def camera(*args):
            yield SyntheticStream((320,320))
        with patch("seedsigner.hardware.camera.camera",camera), \
             patch("seedsigner.hardware.camera.read_yuv420",side_effect=OSError):
            run_generation(host.app,host.display,host.keyboard,"camera_seed")
        self.assertIsNone(host.storage.pending_seed)
        self.assertEqual(host.app.page.name,"Seed tools")

    def test_backup_quiz(self):
        from probe.wallet_ui import ButtonListScreen
        original = ButtonListScreen.display
        checked = []
        def answer(screen):
            title = screen.options["title"]
            if not title.startswith("Verify Word #"):
                return original(screen)
            pos = int(title.split("#")[1])-1
            if not checked:
                checked.append(None)
                return next(i for i,b in enumerate(screen.options["button_data"])
                            if b.button_label != screen.host.storage.pending_seed.mnemonic_list[pos])
            checked.append(pos)
            return next(i for i,b in enumerate(screen.options["button_data"])
                        if b.button_label == screen.host.storage.pending_seed.mnemonic_list[pos])
        with patch.object(ButtonListScreen,"display",answer):
            host,_ = run_tool("5",["4"]+["1"]*50+["ok"]*4+["4","5","ok"])
        self.assertEqual(sorted(checked[1:]),list(range(12)))
        self.assertEqual(host.app.page.name,"Finalize")

    def test_camera_escape(self):
        host,_ = setup([])
        host.keyboard = CameraKeys([],["back"])
        @contextmanager
        def camera(*args):
            yield SyntheticStream((320,320))
        with patch("seedsigner.hardware.camera.camera",camera):
            host.run("camera_seed")
        self.assertIsNone(host.storage.pending_seed)
        self.assertIsNone(host.camera)
