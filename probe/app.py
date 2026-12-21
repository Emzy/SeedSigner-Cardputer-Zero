"""CardputerZero UI around SeedSigner's in-memory BIP39 models."""
from dataclasses import dataclass
from pathlib import Path
import logging
import time

from PIL import Image, ImageDraw, ImageFont
from embit import bip39
from seedsigner.models.seed import Seed, ElectrumSeed, InvalidSeedException
from seedsigner.models.seed_storage import SeedStorage
from seedsigner.models.settings_definition import SettingsConstants as C

from .optics import font

# Never send upstream seed-validation exception details to the launcher journal.
for module in ("models.seed", "models.decode_qr", "views.scan_views"):
    logging.getLogger("seedsigner." + module).disabled = True
ORANGE = "#ff9900"
MUTED = "#b4b4b4"
ICON = ImageFont.truetype(str(Path(__file__).resolve().parents[1] /
                              "seedsigner/resources/seedsigner-icons.otf"), 26)
MENU_KEYS = {"z": "left", "x": "down", "c": "right", "f": "up"}
HOME = ("Scan", "Seeds", "Tools", "Settings")
WORDS = Seed.get_wordlist()


@dataclass
class Page:
    name: str
    index: int = 0


class App:
    def __init__(self):
        self.timeout = 120
        from .settings import SessionSettings
        self.settings = SessionSettings()
        self.reset()

    @property
    def network(self):
        return self.settings.get_value(C.SETTING__NETWORK)

    @network.setter
    def network(self, value):
        self.settings.set_value(C.SETTING__NETWORK, value)

    def reset(self):
        self.storage = SeedStorage()
        self.pages = [Page("Home")]
        self.fingerprints = []
        self.selected = None
        self.clear_entry()

    def clear_entry(self):
        self.storage.discard_pending_mnemonic()
        self.storage.clear_pending_seed()
        self.prefix = ""
        self.position = 0
        self.pending_fp = ""

    @property
    def page(self):
        return self.pages[-1]

    def push(self, name):
        self.pages.append(Page(name))

    def back(self):
        if self.page.name in ("Enter words", "Finalize", "Invalid checksum", "SeedQR error"):
            self.clear_entry()
            while self.page.name not in ("Home", "Load a Seed", "Seed tools"):
                self.pages.pop()
        elif len(self.pages) > 1:
            self.pages.pop()
        elif self.storage.seeds:
            self.push("Exit app?")
        else:
            return "exit"

    def choices(self):
        name = self.page.name
        if name == "In-Memory Seeds":
            return [f"{fp}   " + ("Electrum" if isinstance(seed, ElectrumSeed) else f"{len(seed.mnemonic_list)} words") + (" + pass" if seed.has_passphrase else "")
                    for fp, seed in zip(self.fingerprints, self.storage.seeds)] + ["Load a seed"]
        if name == "Seed options":
            options = ["Backup seed", "Discard seed", "Address explorer", "Export xpub"]
            if (self.settings.get_value(C.SETTING__BIP85_CHILD_SEEDS) == C.OPTION__ENABLED
                    and self.storage.seeds[self.selected].bip85_supported):
                options.append("BIP-85 child seed")
            if self.settings.get_value(C.SETTING__MESSAGE_SIGNING) == C.OPTION__ENABLED:
                options.append("Sign message")
            return tuple(options)
        if name == "Load a Seed":
            choices = ("Scan a SeedQR", "Enter 12-word seed", "Enter 24-word seed", "Public examples")
            if self.settings.get_value(C.SETTING__ELECTRUM_SEEDS) == C.OPTION__ENABLED:
                choices += ("Enter Electrum seed",)
            return choices
        if name == "Finalize":
            mode = self.settings.get_value(C.SETTING__PASSPHRASE)
            options = ("Done", "Review words", "Cancel")
            if mode == C.OPTION__REQUIRED:
                return ("Extension required" if isinstance(self.storage.pending_seed, ElectrumSeed) else "Passphrase required", "Review words", "Cancel")
            return options if mode == C.OPTION__DISABLED else options + (self.storage.pending_seed.passphrase_label,)
        return {
            "Home": HOME,
            "Test seeds only": ("Continue with test data", "Cancel"),
            "Public examples": ("12 words / zero entropy", "24 words / zero entropy"),
            "Discard seed?": ("Keep seed", "Discard from memory"),
            "Invalid checksum": ("Edit last word", "Start over", "Cancel"),
            "SeedQR error": ("Try again", "Cancel"),
            "Tools": ("Animated PSBT", "Static QR", "LCD color check", "QR loopback",
                      "Address explorer", "Verify address", "Scan multisig descriptor", "Seed tools"),
            "Seed tools": ("New seed from camera", "New seed from dice", "Calculate 12th / 24th word"),
            "Settings": (f"Auto-clear: {self.timeout} seconds", "Clear all seeds", "About", "Network: " + dict(C.ALL_NETWORKS)[self.network]),
            "Clear all seeds?": ("Cancel", "Clear and return home"),
            "Exit app?": ("Keep working", "Clear seeds and exit"),
            "About": ("Back",),
        }.get(name, ())

    def begin(self, count):
        self.clear_entry()
        self.storage.init_pending_mnemonic(count)
        self.push("Enter words")

    def validate(self):
        try:
            self.storage.convert_pending_mnemonic_to_pending_seed()
        except InvalidSeedException:
            self.page.name = "Invalid checksum"
            self.page.index = 0
            return
        self.pending_fp = self.storage.pending_seed.get_fingerprint()
        self.page.name = "Finalize"
        self.page.index = 0

    def load_words(self, words):
        if len(words) not in (12, 24):
            raise ValueError("Unsupported mnemonic length")
        self.begin(len(words))
        for i, word in enumerate(words):
            self.storage.update_pending_mnemonic(word, i)
        self.validate()

    def seedqr(self, data):
        if data is None:
            return
        from seedsigner.models.decode_qr import DecodeQR
        from .qr_camera import feed_seedqr
        decoder = DecodeQR()
        feed_seedqr(decoder,data)
        if decoder.is_complete:
            words = decoder.get_seed_phrase()
            if bip39.mnemonic_is_valid(" ".join(words)):
                self.load_words(words)
                return
        self.push("SeedQR error")

    def candidates(self):
        if not self.prefix:
            return []
        return [word for word in WORDS if word.startswith(self.prefix)]

    def edit(self, key):
        if key == "delete":
            if self.prefix:
                self.prefix = self.prefix[:-1]
            elif self.position:
                self.position -= 1
                self.prefix = self.storage.get_pending_mnemonic_word(self.position)
        elif len(key) == 1 and "a" <= key <= "z":
            if len(self.prefix) < 8:
                self.prefix += key
        elif key in ("next", "down", "up", "left", "right"):
            step = -1 if key in ("up","left") else 1
            self.page.index = (self.page.index + step) % max(1, len(self.candidates()))
            return
        elif key in ("ok", " "):
            matches = self.candidates()
            if not matches:
                return
            word = matches[self.page.index]
            self.storage.update_pending_mnemonic(word, self.position)
            self.position += 1
            self.prefix = ""
            if self.position == self.storage.pending_mnemonic_length:
                self.validate()
        self.page.index = 0

    def show_seed(self, seed):
        self.selected = self.storage.seeds.index(seed)
        if self.selected == len(self.fingerprints):
            self.fingerprints.append(seed.get_fingerprint())
        self.clear_entry()
        self.pages = [Page("Home", 1), Page("In-Memory Seeds", self.selected), Page("Seed options")]

    def review_seed(self):
        return self.storage.pending_seed or self.storage.seeds[self.selected]

    def handle(self, key):
        name = self.page.name
        if key == "back":
            return self.back()
        if name == "Enter words":
            return self.edit(key)
        key = MENU_KEYS.get(key, key)
        if name == "Seed options" and key == "8":
            return "seed_psbt"
        if name == "Words":
            last = len(self.review_seed().mnemonic_list) // 6 - 1
            if key in ("up", "left", "4"):
                self.page.index = max(0, self.page.index-1)
            elif key in ("down", "right", "ok", "next", "5"):
                if self.page.index == last:
                    return self.back()
                self.page.index += 1
            return
        items = self.choices()
        if key in ("up", "down", "left", "right", "next"):
            step = -1 if key in ("up", "left") else 1
            if name == "Home" and key != "next":
                # Wrap within the current row or column of the 2x2 grid.
                row, column = divmod(self.page.index, 2)
                if key in ("up", "down"):
                    row = (row + step) % 2
                else:
                    column = (column + step) % 2
                self.page.index = 2 * row + column
                return
            self.page.index = (self.page.index + step) % len(items)
            return
        if key in ("4", "5", "6", "7"):
            i = self.page.index // 4 * 4 + int(key) - 4
            if i >= len(items):
                return
        elif key == "ok":
            i = self.page.index
        else:
            return
        self.page.index = i
        if name == "Home":
            if i == 0:
                return "scan_qr"
            self.push(("","In-Memory Seeds" if self.storage.seeds else "Test seeds only","Tools","Settings")[i])
            if i == 3:
                return "settings"
        elif name == "Test seeds only":
            if i:
                return self.back()
            self.page.name = "Load a Seed"
        elif name == "In-Memory Seeds":
            if i == len(self.storage.seeds):
                self.push("Load a Seed")
            else:
                self.selected = i
                self.push("Seed options")
        elif name == "Load a Seed":
            if not i:
                return "seedqr"
            if i == 4:
                return "electrum"
            if i == 3:
                self.push("Public examples")
            else:
                self.begin(12 if i == 1 else 24)
        elif name == "Public examples":
            self.pages.pop()
            self.load_words(bip39.mnemonic_from_bytes(bytes(16 if i == 0 else 32)).split())
        elif name == "Invalid checksum":
            if i == 2:
                return self.back()
            count = self.storage.pending_mnemonic_length
            if i == 1:
                self.pages.pop()
                self.begin(count)
            else:
                self.page.name = "Enter words"
                self.position = count-1
                self.prefix = ""
        elif name == "SeedQR error":
            self.pages.pop()
            if not i:
                return "seedqr"
        elif name == "Finalize":
            if i == 3 or (i == 0 and self.settings.get_value(C.SETTING__PASSPHRASE) == C.OPTION__REQUIRED):
                return "passphrase"
            if i == 2:
                return self.back()
            if i == 1:
                self.push("Words")
            else:
                self.show_seed(self.storage.finalize_pending_seed())
        elif name == "Seed options":
            if i >= 2:
                return {"Address explorer":"explore", "Export xpub":"export",
                        "BIP-85 child seed":"bip85", "Sign message":"sign_message"}[items[i]]
            if i == 0:
                return "backup"
            self.push("Discard seed?")
        elif name == "Discard seed?":
            if not i:
                return self.back()
            self.storage.seeds.pop(self.selected)
            self.fingerprints.pop(self.selected)
            self.selected = None
            self.pages = [Page("Home", 1)]
            if self.storage.seeds:
                self.push("In-Memory Seeds")
        elif name == "Seed tools":
            return ("camera_seed", "dice_seed", "final_word")[i]
        elif name == "Tools":
            if i == 7:
                return self.push("Seed tools")
            return ("animated", "static", "colors", "scan", "address_explorer", "verify_address", "descriptor")[i]
        elif name == "Settings":
            if i == 3:
                networks = [code for code, _ in C.ALL_NETWORKS]
                self.network = networks[(networks.index(self.network)+1) % len(networks)]
            elif i == 0:
                self.timeout = {60:120, 120:300, 300:60}[self.timeout]
            else:
                self.push("Clear all seeds?" if i == 1 else "About")
        elif name in ("Clear all seeds?", "Exit app?"):
            if not i:
                return self.back()
            self.reset()
            if name == "Exit app?":
                return "exit"
        elif name == "About":
            return self.back()


def render(app, home_buttons=None):
    image = Image.new("RGB", (320, 170), "black")
    draw = ImageDraw.Draw(image)
    name, index = app.page.name, app.page.index

    def label(x, y, text, size=15, color="white", anchor="lm"):
        draw.text((x,y), text, fill=color, font=font(size), anchor=anchor)

    title = name
    footer = "ZXCF  Move    Enter  Select    Esc  Back"
    if name == "Home":
        footer = "ZXCF Move   Enter   8 App   Esc Exit"
        buttons = ([(b.button_label,b.icon_name) for b in home_buttons] if home_buttons
                   else zip(HOME, "\ue900\ue901\ue903\ue902"))
        for i, (text, icon) in enumerate(buttons):
            x, y = 5+157*(i%2), 30+58*(i//2)
            active = i == index
            color = "black" if active else "white"
            draw.rounded_rectangle((x,y,x+151,y+52), radius=9, fill=ORANGE if active else "#262626")
            draw.text((x+22,y+26), icon, font=ICON, fill=color, anchor="mm")
            label(x+44,y+26,text,17,color)
            label(x+139,y+12,str(i+4),11, color if active else MUTED,"mm")
    elif name == "Enter words":
        title = f"Word {app.position+1} / {app.storage.pending_mnemonic_length}"
        matches = app.candidates()
        label(12,48,app.prefix+"_",22,ORANGE)
        if matches:
            label(306,48,f"{index+1} / {len(matches)}",14,MUTED,"rm")
            for row in range(min(3,len(matches))):
                label(14,79+row*23,("> " if row == 0 else "  ")+matches[(index+row)%len(matches)],
                      17,"white" if row == 0 else MUTED)
        elif app.prefix:
            label(12,90,"No match. Use Backspace.",15)
        else:
            label(12,85,"Type a BIP39 word prefix.",16)
            label(12,115,"Backspace edits the last word.",14,MUTED)
        footer = "Tab  Cycle     Enter  Accept     Esc  Cancel"
    elif name == "Words":
        words = app.review_seed().mnemonic_list
        title = f"Seed words   {index+1}/{len(words)//6}"
        for j in range(6):
            pos = index*6+j
            x, y = 6+157*(j//3), 49+36*(j%3)
            label(x,y,f"{pos+1:02}",13,ORANGE)
            label(x+25,y,words[pos],17)
        footer = "4  Prev        5  Next / Done        Esc  Back"
    else:
        info = {
            "Test seeds only":"Never enter a real wallet seed.",
            "Seed tools":"Test only. Never fund these seeds.",
            "Invalid checksum":"Check the words and their order.",
            "Exit app?":"All loaded seeds will be discarded.",
            "Clear all seeds?":"This removes every loaded seed.",
            "SeedQR error":"Use SeedQR or CompactSeedQR.",
            "About":"CardputerZero 0.14.0 / SeedSigner 0.8.8",
        }.get(name)
        if name == "Finalize":
            info = f"{app.pending_fp}    {len(app.storage.pending_seed.mnemonic_list)} words"
            if isinstance(app.storage.pending_seed, ElectrumSeed):
                info += "   Electrum"
        if name in ("Discard seed?", "Seed options"):
            info = app.fingerprints[app.selected] + ("   + passphrase" if app.storage.seeds[app.selected].has_passphrase else "")
        if info:
            label(10,40,info,14,ORANGE)
        items = app.choices()
        start = (index//4)*4
        if len(items) > 4:
            title += f"  {index+1}/{len(items)}"
        spacing = 23 if info and len(items) >= 4 else 29
        for row, item in enumerate(items[start:start+4]):
            y = (51 if info else 29)+spacing*row
            active = (start+row == index)
            draw.rounded_rectangle((5,y,314,y+spacing-3),radius=6,fill=ORANGE if active else "#252525")
            label(15,y+(spacing-3)//2,str(4+row),13,"black" if active else ORANGE)
            label(39,y+(spacing-3)//2,item,16,"black" if active else "white")
    if name == "Seed options":
        footer = "ZXCF Move   8 PSBT   Enter Select   Esc Back"
    label(8,13,title,17)
    label(312,13,"TEST ONLY",12,ORANGE,"rm")
    label(160,157,footer,12,MUTED,"mm")
    return image


def key_name(code):
    for start, row in ((2, "1234567890"), (16,"qwertyuiop"), (30,"asdfghjkl"), (44,"zxcvbnm")):
        if start <= code < start + len(row):
            return row[code-start]
    return {1:"back", 14:"delete", 15:"next", 28:"ok", 57:" ", 103:"up",
            105:"left",106:"right",108:"down"}.get(code)


def run(display, keys):
    from .device import Keyboard
    from .navigation import run_menu
    run_menu(App(), display, Keyboard(keys))
