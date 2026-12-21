"""CardputerZero input, review and approval for SeedSigner views."""
import json
from seedsigner.views.scan_views import ScanView
from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON as BACK
from seedsigner.gui.screens.psbt_screens import CancelTransaction, UnsupportedTransaction
from .wallet_ui import Screen, lines, ORANGE, MUTED


class MessageScan(ScanView):
    instructions_text = "Sign message"
    invalid_qr_type_message = "Expected a signmessage QR"

    @property
    def is_valid_qr_type(self):
        return self.decoder.is_sign_message


class SeedBIP85SelectChildIndexScreen(Screen):
    def display(self):
        digits = ""
        seed = self.host.storage.seeds[self.host.app.selected]
        while True:
            self.start_frame("BIP-85 child index")
            self.label(9,43,"Parent   " + seed.get_fingerprint(self.host.app.network),14,ORANGE)
            self.label(9,78,digits or "0",22)
            self.label(9,119,"Range   0 to 2147483647",14,MUTED)
            key = self.wait("Backspace Edit    Esc Back    Enter Derive")
            if key == "back":
                return BACK
            if key == "ok":
                return digits or "0"
            if key == "delete":
                digits = digits[:-1]
            elif len(key)==1 and key in "0123456789":
                # Preserve the first overflow digit for upstream range validation.
                if len(digits)<=10:
                    digits = (digits + key).lstrip("0") or "0"


class SeedSignMessageConfirmMessageScreen(Screen):
    def display(self):
        data = self.host.sign_message_data
        if "paged_message" not in data:
            # Show whitespace, quotes and control characters unambiguously.
            # Only the display is escaped. Upstream signs the original message.
            rendered = json.dumps(data["message"],ensure_ascii=True)
            rows = lines(rendered,298,14)
            data["paged_message"] = [rows[i:i+5] for i in range(0,len(rows),5)]
        pages = data["paged_message"]
        page = self.options["page_num"]
        while True:
            self.start_frame(f"Message {page+1}/{len(pages)}")
            self.label(9,33,"Quoted text   /   Escapes shown",11,MUTED)
            for i,row in enumerate(pages[page]):
                self.label(9,54+20*i,row,14)
            key = self.wait("Esc Back    Q Cancel    Enter Next")
            if key == "back":
                return BACK
            if key == "q":
                raise CancelTransaction
            if key == "ok":
                return 0


class SeedSignMessageConfirmAddressScreen(Screen):
    def display(self):
        d = self.options
        seed = self.host.sign_message_data["seed"]
        rows = lines(d["derivation_path"],298,14) + lines(d["address"],298,14)
        if len(rows)>4:
            raise UnsupportedTransaction("Signing address or path too long to review.")
        self.start_frame("Sign message?")
        self.label(9,39,"Signer   "+seed.get_fingerprint(self.host.app.network),14,ORANGE)
        for i,row in enumerate(rows):
            self.label(9,63+i*21,row,14)
        self.label(160,156,"Esc Back     Q Cancel     S Sign",13,ORANGE,"mm")
        self.host.display.show(self.image)
        self.host.keyboard.discard_buffered()
        while True:
            key = self.host.keyboard.next(self.host.app.timeout)
            if key is None:
                raise TimeoutError
            if key == "back":
                return BACK
            if key == "q":
                raise CancelTransaction
            if key == "s":
                return 0
