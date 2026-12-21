"""CardputerZero presentation and input for SeedSigner's SeedQR views."""
from threading import Lock
from PIL import Image, ImageDraw
from qrcode.util import QRData, MODE_8BIT_BYTE

from seedsigner.controller import Controller, active
from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON as BACK
from seedsigner.helpers.qr import QR as UpstreamQR
from .app import MENU_KEYS, ORANGE, MUTED
from .camera_ui import Fonts, GUIConstants as CameraConstants
from .seed_ui import CancelGeneration
from .wallet_ui import Screen, WarningScreen


def run_backup(app, display, keyboard, action="backup"):
    host = Controller(app, display, keyboard)
    try:
        host.run(action)
    except CancelGeneration:
        return
    except TimeoutError:
        raise
    except Exception:
        # Keep payloads and decoder exceptions out of the launcher journal.
        token = active.set(host)
        try:
            if action == "bip85":
                WarningScreen(title="BIP-85",text="Unable to derive or display child words.").display()
            else:
                WarningScreen(title="Backup stopped",text="Could not display or scan the backup.").display()
        finally:
            active.reset(token)


class QR(UpstreamQR):
    def qrimage(self, data, **kwargs):
        # Keep even all-ASCII compact entropy in byte mode. Otherwise qrcode
        # can shrink numeric bytes into a different grid from the paper template.
        if isinstance(data,bytes):
            data = QRData(data, mode=MODE_8BIT_BYTE)
        return super().qrimage(data, **kwargs)


class SeedTranscribeSeedQRFormatScreen(Screen):
    def display(self):
        return self.select(self.options["title"],[b.button_label for b in self.options["button_data"]],
                           ["Backs up words only.", "Passphrase is separate."])


class SeedTranscribeSeedQRWholeQRScreen(Screen):
    def display(self):
        n = self.options["num_modules"]
        data = self.options["qr_data"]
        side = 170//(n+8)*(n+8)
        code = QR().qrimage(data, width=side, height=side, border=4, background_color="white")
        while True:
            self.image = Image.new("RGB",(320,170))
            self.draw = ImageDraw.Draw(self.image)
            self.draw.rectangle((0,0,169,169),fill="white")
            self.image.paste(code, ((170-side)//2,)*2)
            self.label(177,17,"CompactSeedQR" if isinstance(data,bytes) else "SeedQR",14,ORANGE)
            self.label(177,43,f"{n} x {n} modules",14)
            self.label(177,75,"PRIVATE / LAB",13,"#ff7369")
            self.label(177,119,"Enter  Zoom",14)
            self.label(177,148,"Esc  Back",13,MUTED)
            self.host.display.show(self.image)
            key = self.host.keyboard.next(self.host.app.timeout)
            if key is None:
                raise TimeoutError
            if key == "back":
                return BACK
            if key == "ok":
                return 0


class SeedTranscribeSeedQRConfirmQRPromptScreen(Screen):
    def display(self):
        return self.select(self.options["title"],[b.button_label for b in self.options["button_data"]],
                           ["Scan your copy to check the words.", "Done skips verification."])


class HardwareButtonsConstants:
    KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN = "left","right","up","down"
    KEYS__LEFT_RIGHT_UP_DOWN = [KEY_LEFT,KEY_RIGHT,KEY_UP,KEY_DOWN]
    KEYS__ANYCLICK = ["ok"," ","back"]


class GUIConstants(CameraConstants):
    FIXED_WIDTH_EMPHASIS_FONT_NAME = "default"
    BUTTON_SELECTED_FONT_COLOR = "black"

    @staticmethod
    def get_body_font_size():
        return 17


class BaseScreen(Screen):
    # The unmodified upstream zoom screen uses a square virtual canvas.
    # Scaling by 2/3 maps each 24-pixel module to exactly 16 LCD pixels.
    canvas_width = canvas_height = 240

    def __post_init__(self):
        self.host = active.get()
        self.renderer = self.hw_inputs = self
        self.lock = Lock()

    def display(self):
        self._render()
        return self._run()

    def wait_for(self, keys):
        while True:
            key = self.host.keyboard.next(self.host.app.timeout)
            if key is None:
                raise TimeoutError
            key = MENU_KEYS.get(key,key)
            if key in keys:
                return key

    def show_image(self, image, alpha_overlay):
        square = Image.alpha_composite(image.convert("RGBA"),alpha_overlay)
        self.image = Image.new("RGB",(320,170))
        self.draw = ImageDraw.Draw(self.image)
        self.image.paste(square.resize((160,160), Image.Resampling.LANCZOS),(5,5))
        self.label(174,19,f"Zone {chr(65+self.cur_zone_y)}-{self.cur_zone_x+1}",18,ORANGE)
        self.label(174,47,f"{self.num_modules} x {self.num_modules} SeedQR",13)
        self.label(174,80,"Z left   C right",13)
        self.label(174,101,"F up    X down",13)
        self.label(174,145,"Enter  Finish",14,MUTED)
        self.host.display.show(self.image)

    def show_image_pan(self, image, x, y, next_x, next_y, rate, alpha_overlay):
        # A single redraw keeps keyboard navigation responsive over fbdev.
        self.show_image(image.crop((next_x,next_y,next_x+240,next_y+240)),alpha_overlay)
