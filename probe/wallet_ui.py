"""Small LCD and evdev implementations of the Screen interfaces used by upstream views."""
import string
import time
from types import SimpleNamespace
from PIL import Image, ImageDraw

from seedsigner.controller import active
from seedsigner.models.settings_definition import SettingsConstants as C
from .app import MENU_KEYS, MUTED, ORANGE
from .optics import font, qr


def lines(text, width, size):
    face = font(size)
    result, current = [], ""
    for char in text:
        if face.getlength(current + char) > width:
            result.append(current)
            current = ""
        current += char
    return result + [current]


class Screen:
    def __init__(self, **options):
        self.host = active.get()
        self.options = options

    def start_frame(self, title):
        self.image = Image.new("RGB", (320,170))
        self.draw = ImageDraw.Draw(self.image)
        self.label(8, 13, title, 13 if font(16).getlength(title)>210 else 16)
        target = self.host.unverified_address
        network = dict(C.ALL_NETWORKS)[target["network"] if target else self.host.app.network]
        self.label(313, 13, network + " / LAB", 11, ORANGE, "rm")

    def label(self, x, y, text, size=14, color="white", anchor="lm"):
        self.draw.text((x,y), text, fill=color, font=font(size), anchor=anchor)

    def wait(self, footer):
        self.label(160, 157, footer, 12, MUTED, "mm")
        self.host.display.show(self.image)
        key = self.host.keyboard.next(self.host.app.timeout)
        if key is None:
            raise TimeoutError
        return key

    def select(self, title, labels, info=(), index=0, back=True):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        count = min(4, (119 - 18*len(info)) // 27)
        while True:
            self.start_frame(title)
            for row, text in enumerate(info):
                self.label(9, 39+row*18, text, 13, ORANGE)
            first = index // count * count
            for offset, text in enumerate(labels[first:first+count]):
                y = 29 + 18*len(info) + 28*offset
                selected = first+offset == index
                self.draw.rounded_rectangle((5,y,314,y+25), radius=5, fill=ORANGE if selected else "#252525")
                self.label(14,y+12,str(4+offset),13,"black" if selected else ORANGE)
                self.label(37,y+12,text,15,"black" if selected else "white")
            footer = "ZXCF Move   Enter Select"
            if len(labels) > count:
                footer += f"   {index+1}/{len(labels)}"
            if back:
                footer += "   Esc Back"
            key = self.wait(footer)
            key = MENU_KEYS.get(key,key)
            if key == "back":
                return RET_CODE__BACK_BUTTON if back else 0
            if key == "ok":
                return index
            if key in ("4","5","6","7") and int(key)-4 < min(count, len(labels)-first):
                return first + int(key)-4
            if key in ("up","left","down","right","next"):
                index = (index + (-1 if key in ("up","left") else 1)) % len(labels)


class LoadingScreenThread(Screen):
    # The panel retains its last frame while the upstream view computes.
    def start(self):
        self.start_frame("SeedSigner")
        self.label(160,82,self.options["text"],16,ORANGE,"mm")
        self.host.display.show(self.image)

    def stop(self):
        pass


class ButtonListScreen(Screen):
    def display(self):
        choice = self.select(self.options["title"], [b.button_label for b in self.options["button_data"]])
        if not self.options.get("show_back_button",True) and choice >= len(self.options["button_data"]):
            from .seed_ui import CancelGeneration
            raise CancelGeneration
        return choice


class WarningScreen(Screen):
    def display(self):
        opts = self.options
        buttons = [b.button_label for b in opts.get("button_data", [])] or ["Continue"]
        return self.select(opts.get("title") or opts["status_headline"], buttons,
                           lines(opts["text"], 298, 13), back=opts.get("show_back_button",True))


class SeedAddPassphraseScreen(Screen):
    KEYBOARD__LOWERCASE_BUTTON_TEXT = "abc"

    def display(self):
        text = self.options["passphrase"]
        while True:
            self.start_frame(self.options["title"])
            self.label(9,40,f"Public tests only   /   {len(text)} chars",13,ORANGE)
            visible = lines(text.replace(" ", "·") + "_", 298, 16)
            for row, part in enumerate(visible[-3:]):
                self.label(9,63+row*20,part,16)
            self.label(9,131,"Shift for caps   Tab symbols   · space",13,MUTED)
            key = self.wait("Enter  Review      Esc  Cancel")
            if key == "ok":
                return {"passphrase":text}
            if key == "back":
                return {"passphrase":text, "is_back_button":True}
            if key == "delete":
                text = text[:-1]
            elif key == "next":
                symbol = self.symbol()
                if symbol:
                    text += symbol
            elif len(key) == 1 and key.isprintable():
                text += key

    def symbol(self):
        index = 0
        while True:
            self.start_frame("Insert symbol")
            for i, char in enumerate(string.punctuation):
                x, y = 9+38*(i%8), 29+29*(i//8)
                if i == index:
                    self.draw.rounded_rectangle((x,y,x+33,y+26),radius=5,fill=ORANGE)
                self.label(x+17,y+13,char,18,"black" if i == index else "white","mm")
            key = self.wait("ZXCF Move    Enter Insert    Esc Back")
            key = MENU_KEYS.get(key,key)
            if key == "ok":
                return string.punctuation[index]
            if key == "back":
                return None
            index = (index + {"left":-1,"right":1,"next":1,"up":-8,"down":8}.get(key,0)) % 32


class SeedReviewPassphraseScreen(Screen):
    def display(self):
        opts = self.options
        chunks = lines(opts["passphrase"].replace(" ", "·"), 298, 15)
        page = 0
        while True:
            self.start_frame("Review " + self.host.storage.pending_seed.passphrase_label)
            self.label(9,37,opts["fingerprint_without"]+"  >  "+opts["fingerprint_with"],16,ORANGE)
            self.label(9,58,f"{len(opts['passphrase'])} chars   · space   {page+1}/{(len(chunks)+2)//3}",12,MUTED)
            for row, text in enumerate(chunks[3*page:3*page+3]):
                self.label(9,80+row*20,text,15)
            last = 3*page+3 >= len(chunks)
            key = self.wait("Esc Edit    Z Prev    Enter " + ("Done" if last else "Next"))
            if key == "back":
                return 0
            if key in ("z","left","up","f"):
                page = max(0,page-1)
            if key == "ok":
                if last:
                    return 1
                page += 1


class ToolsAddressExplorerAddressTypeScreen(Screen):
    def display(self):
        data = self.host.address_explorer_data
        wallet = self.options["wallet_descriptor_display_name"]
        if not wallet:
            wallet = self.options["fingerprint"]+"   "+data["derivation_path"]
        return self.select("Address explorer", [b.button_label for b in self.options["button_data"]], [wallet])


class ToolsAddressExplorerAddressListScreen(Screen):
    def display(self):
        opts = self.options
        start = opts["start_index"]
        labels = [f"{i+start}   {addr[:11]}...{addr[-9:]}" for i,addr in enumerate(opts["addresses"])]
        labels.append("Next 10 addresses")
        # Selection drives pagination here, so no pixel scroll offset is needed.
        self.buttons = [SimpleNamespace(scroll_y=0)]
        result = self.select(opts["title"],labels,index=opts["selected_button"])
        if result < len(opts["addresses"]):
            self.host.address_label = ("Change" if opts["title"].startswith("Change") else "Receive") + f" #{start+result}"
        return result


class SeedExportXpubCustomDerivationScreen(Screen):
    """Physical-keyboard equivalent of SeedSigner's m/ path editor."""
    def display(self):
        from embit import bip32
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        path = self.options["initial_value"]
        overflow = False
        error = ""
        while True:
            self.start_frame("Derivation Path")
            for row,part in enumerate(lines(path + "_", 298, 14)):
                self.label(9,39+row*19,part,14,ORANGE)
            self.label(9,132,error or "Sym+N, Space or S = /    H = '",13,MUTED)
            key = self.wait("Backspace Edit    Esc Back    Enter Save")
            # Scope separator aliases to the path editor. Passphrases stay literal.
            if key in (" ", "s", "S", "?", "\\"):
                key = "/"
            error = ""
            if key == "back":
                return RET_CODE__BACK_BUTTON
            if overflow:
                if key == "delete":
                    overflow = False
                else:
                    error = "Too long. Backspace to resume."
                continue
            if key == "delete":
                path = path[:-1] if len(path)>2 else path
            elif key == "ok":
                try:
                    parsed = bip32.parse_path(path)
                    canonical = bip32.path_to_str(parsed).replace("h", "'")
                    if path == canonical and all(index < 2**32 for index in parsed):
                        return path
                except (ValueError, IndexError):
                    pass
                error = "Use levels 0–2147483647, optional '"
            elif key in ("h","H","'","/") or (len(key)==1 and key in "0123456789"):
                updated = path + ("'" if key in ("h","H") else key)
                if len(lines(updated + "_",298,14)) > 5:
                    overflow = True
                    error = "Too long. Backspace to resume."
                else:
                    path = updated


class SeedExportXpubDetailsScreen(Screen):
    def display(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        opts = self.options
        heading = opts["fingerprint"]+"   "+opts["derivation_path"]
        if font(14).getlength(heading) > 298:
            self.start_frame("Check derivation path")
            for row, part in enumerate(lines(opts["derivation_path"],298,14)):
                self.label(9,39+row*19,part,14,ORANGE)
            while True:
                key = self.wait("Esc Back    Enter Review xpub")
                if key == "back":
                    return RET_CODE__BACK_BUTTON
                if key == "ok":
                    break
            heading = opts["fingerprint"]
        self.start_frame("Export xpub")
        self.label(8,36,heading,14,ORANGE)
        for row, part in enumerate(lines(opts["xpub"], 300, 13)):
            self.label(9,56+row*18,part,13)
        while True:
            key = self.wait("Enter  Show QR       Esc  Back")
            if key == "ok":
                return 0
            if key == "back":
                return RET_CODE__BACK_BUTTON


class QRDisplayScreen(Screen):
    def display(self):
        from seedsigner.models.encode_qr import GenericStaticQrEncoder
        encoder = self.options["qr_encoder"]
        signature = self.host.sign_message_data is not None
        address = isinstance(encoder, GenericStaticQrEncoder) and not signature
        count = encoder.seq_len()
        index = 0
        paused = False
        frame = encoder.next_part()
        limit = time.monotonic() + self.host.app.timeout
        while True:
            self.image = Image.new("RGB",(320,170))
            self.draw = ImageDraw.Draw(self.image)
            code = qr(frame,170)
            self.draw.rectangle((0,0,169,169),fill="white")
            self.image.paste(code, ((170-code.width)//2,(170-code.height)//2))
            self.label(177,14,self.host.address_label if address else ("Signature" if signature else "Export xpub"),14,ORANGE)
            self.label(177,34,dict(C.ALL_NETWORKS)[self.host.app.network]+" / LAB",11,MUTED)
            if signature:
                self.label(177,64,"Bitcoin message",13)
                self.label(177,88,"Base64",13)
                self.label(177,116,"Test only",13,ORANGE)
            elif address:
                for row, part in enumerate(lines(frame,137,12)):
                    self.label(177,55+row*17,part,12)
            else:
                path = encoder.derivation
                if font(12).getlength(path) > 137:
                    path = "Custom path"
                self.label(177,61,path,12)
                if count > 1:
                    self.label(177,87,f"Frame {index+1}/{count}",14)
                    self.label(177,111,"8 Resume" if paused else "8 Pause",13)
            self.label(177,151,"Esc  Back" if address else "Esc  Home",13,MUTED)
            self.host.display.show(self.image)
            delay = limit - time.monotonic()
            if delay <= 0:
                raise TimeoutError
            key = self.host.keyboard.next(delay if count == 1 or paused else min(.32,delay))
            if key in ("back","ok"):
                return
            if key == "8":
                paused = not paused
            if not paused and count > 1:
                frame = encoder.next_part()
                index = (index+1) % count


class LoadMultisigWalletDescriptorScreen(Screen):
    def display(self):
        choice = self.select("Verify wallet", [b.button_label for b in self.options["button_data"]],
                             ["Use your wallet's public descriptor."])
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        return 1 if choice == RET_CODE__BACK_BUTTON else choice


class MultisigWalletDescriptorScreen(Screen):
    def display(self):
        from seedsigner.gui.screens.psbt_screens import Review
        rows = ["Cosigner fingerprints"] + self.options["fingerprints"]
        return Review().pages("Multisig   " + self.options["policy"], rows,
                              last=self.options["button_data"][0].button_label)


class SeedSelectSeedScreen(Screen):
    def display(self):
        opts = self.options
        return self.select(opts["title"], [b.button_label for b in opts["button_data"]],
                           lines(opts["text"], 298, 13))


AddressVerificationSigTypeScreen = SeedSelectSeedScreen


class SeedAddressVerificationScreen(Screen):
    """Poll the upstream worker without blocking the keyboard or inactivity timer."""
    def display(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        from .device import remaining
        d = self.options
        deadline = time.monotonic() + self.host.app.timeout
        worker = d["worker"]
        while worker.is_alive():
            self.start_frame("Verify address")
            self.label(9,38, d["sig_type"] + "   " + d["network"], 14, ORANGE)
            for i, part in enumerate(lines(d["address"], 300, 13)):
                self.label(9,60+18*i,part,13)
            self.label(9,128,f"Checking receive + change   #{d['threadsafe_counter'].cur_count}",14)
            self.label(160,157,"4 Skip 10     5 Cancel     Esc Back",13,MUTED,"mm")
            self.host.display.show(self.image)
            key = self.host.keyboard.next(min(.15, remaining(deadline)))
            if key == "back":
                return RET_CODE__BACK_BUTTON
            if key in ("4","5"):
                return int(key)-4
        if d["verified_index"].cur_count is None:
            raise ValueError("Address search stopped")
        return 0


class SeedAddressVerificationSuccessScreen(Screen):
    def display(self):
        from seedsigner.gui.screens.psbt_screens import Review
        d = self.options
        branch = "Change" if d["verified_index_is_change"] else "Receive"
        source = "Multisig descriptor" if self.host.multisig_wallet_descriptor else "Single signature"
        rows = [source, f"{branch} #{d['verified_index']}", d["address"]]
        return Review().pages("Address verified", rows, last="Home")


class DireWarningScreen(WarningScreen):
    def display(self):
        # Do not let extra dice keystrokes dismiss the privacy warning.
        self.host.keyboard.discard_buffered()
        self.options.setdefault("title",self.options.get("status_headline") or "Keep words private")
        self.options.setdefault("button_data",[SimpleNamespace(button_label="I understand")])
        return super().display()


class SeedWordsScreen(Screen):
    def display(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        d = self.options
        while True:
            self.start_frame(d["title"])
            for i,word in enumerate(d["words"]):
                y = 44+27*i
                self.label(16,y,str(1+4*d["page_index"]+i),15,ORANGE)
                self.label(60,y,word,19)
            key = self.wait("Esc Back     Enter Next")
            if key == "back":
                return RET_CODE__BACK_BUTTON
            if key == "ok":
                return 0


class SeedWordsBackupTestPromptScreen(Screen):
    def display(self):
        from .seed_ui import CancelGeneration
        labels = [b.button_label for b in self.options["button_data"]]
        choice = self.select("Verify backup?",labels,["Check each word against your copy."])
        if choice >= len(labels):
            raise CancelGeneration
        return choice


class SeedMnemonicEntryScreen(Screen):
    def display(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        prefix = "".join(self.options["initial_letters"])
        if prefix == "a":
            prefix = ""
        index = 0
        while True:
            matches = [w for w in self.options["wordlist"] if w.startswith(prefix)] if prefix else []
            self.start_frame(self.options["title"])
            self.label(12,48,prefix+"_",21,ORANGE)
            if matches:
                self.label(12,89,matches[index],20)
                self.label(12,122,f"{index+1} / {len(matches)}",13,MUTED)
            else:
                self.label(12,89,"No match" if prefix else "Type a BIP39 word prefix.")
            key = self.wait("Tab Cycle     Enter Accept     Esc Back")
            if key == "back" or (key == "delete" and not prefix):
                return RET_CODE__BACK_BUTTON
            if key in ("ok"," ") and matches:
                return matches[index]
            if key in ("next","down","up","left","right") and matches:
                index = (index + (-1 if key in ("up","left") else 1)) % len(matches)
            elif key == "delete":
                prefix,index = prefix[:-1],0
            elif len(key)==1 and "a" <= key <= "z" and len(prefix)<8:
                prefix,index = prefix+key,0
