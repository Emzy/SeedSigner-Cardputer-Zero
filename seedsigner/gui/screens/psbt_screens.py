"""LCD adapters only. SeedSigner views supply the data, warnings and decisions."""
import time
from PIL import Image, ImageDraw
from probe.wallet_ui import Screen, ButtonListScreen, lines
from probe.optics import qr
from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON as BACK

AMBER = "#ff9900"
RED = "#ff7369"


class AmountScreen(Screen):
    def amount(self, sats):
        from types import SimpleNamespace
        from seedsigner.gui.amount_units import amount_units
        units = amount_units(SimpleNamespace(total_sats=sats), self.host.get_value("denomination"))
        if units == "sats":
            return f"{sats:,} sats"
        whole, fraction = divmod(sats, 100000000)
        if units == "btc":
            return f"{whole}.{fraction:08} BTC"
        cents, remainder = divmod(fraction, 1000000)
        return f"{whole}.{cents:02} BTC | {remainder:,} sats"


class Review(AmountScreen):
    def pages(self, title, rows, *, last="Next", can_back=True, warning=False):
        # Wrap every field, including unusually long addresses, paths and data.
        body = [part for row in rows for line in row.split("\n") for part in lines(line, 298, 14)]
        page = 0
        count = max(1, (len(body)+4)//5)
        while True:
            self.start_frame(title)
            if count > 1:
                self.label(308,29,f"{page+1}/{count}",10,AMBER,"rm")
            for i, part in enumerate(body[page*5:page*5+5]):
                self.label(9,43+21*i,part,14,RED if warning and i == 0 else "white")
            button = last if page == count-1 else "Next"
            key = self.wait(("Esc Back    " if can_back or page else "") + "Enter " + button)
            if key == "q":
                raise CancelTransaction
            if key == "back":
                if page:
                    page -= 1
                elif can_back:
                    return BACK
            elif key == "ok":
                if page == count-1:
                    return 0
                page += 1


class WarningScreen(Review):
    def display(self):
        d = self.options
        rows = [s for s in (d.get("title"),d.get("status_headline"),d.get("text")) if s]
        buttons = d.get("button_data", [])
        return self.pages("PSBT warning",rows,last=buttons[0].button_label if buttons else "OK",
                          can_back=d.get("show_back_button",True),warning=True)


DireWarningScreen = LargeIconStatusScreen = WarningScreen


class PSBTOverviewScreen(Review):
    def display(self):
        d = self.options
        if (d["num_change_outputs"] or d["num_self_transfer_outputs"]) and not d["change_amount"]:
            raise UnsupportedTransaction("Cannot review zero-value change.")
        if not self.host.psbt.outputs:
            raise UnsupportedTransaction("Transaction has no outputs.")
        return self.pages("Multisig transaction" if self.host.psbt_parser.is_multisig else "Transaction", [
            f"Signer  {self.host.psbt_seed.get_fingerprint()}",
            f"Inputs {d['num_inputs']}    Recipients {len(d['destination_addresses'])}",
            f"{d['num_change_outputs']} change    {d['num_self_transfer_outputs']} self    {len(d['op_return_amounts'])} data",
            f"Send  {self.amount(d['spend_amount'])}",
            f"Fee  {self.amount(d['fee_amount'])}" + ("  HIGH" if d["is_high_fee_tx"] else ""),
        ])


class PSBTMathScreen(Review):
    def display(self):
        d = self.options
        return self.pages("Amounts in sats", [
            f"Inputs      {d['input_amount']:,}",
            f"Send      - {d['spend_amount']:,}",
            f"Burn      - {d['burn_amount']:,}",
            f"Fee        - {d['fee_amount']:,}",
            f"Return    {d['change_amount']:,}",
        ])


class PSBTAddressDetailsScreen(Review):
    def display(self):
        d = self.options
        return self.pages(d["title"], [f"{self.amount(d['amount'])}",d["address"]])


class PSBTChangeDetailsScreen(Review):
    RENDER_CHANGE_AS__UNDECORATED = "plain"
    RENDER_CHANGE_AS__VERIFIED = "verified"
    RENDER_CHANGE_AS__WARNING = "warning"

    def display(self):
        d = self.options
        verified = d["render_change_as"] == self.RENDER_CHANGE_AS__VERIFIED
        warning = d["render_change_as"] == self.RENDER_CHANGE_AS__WARNING
        status = "Verified" if verified else ("Unverified" if warning else "No descriptor")
        rows = [f"{self.amount(d['amount'])}",d["address"],status+"  "+d["fingerprint"],d["derivation_path"]]
        if d["is_address_index_beyond_window"]:
            rows.append("Distant address index")
        if verified:
            return self.pages(d["title"],rows)
        while self.pages(d["title"],rows,last="Options",warning=warning) != BACK:
            selected = self.select(status,[b.button_label for b in d["button_data"]])
            if selected != BACK:
                return selected
        return BACK


class PSBTOpReturnScreen(Review):
    def display(self):
        d = self.options
        return self.pages(d["title"],[f"Burn  {self.amount(d['burn_amount'])}", "Data (hex)",
                                      d["op_return_data"].hex() or "(empty)"])


class UnsupportedTransaction(Exception):
    pass


class PSBTFinalizeScreen(AmountScreen):
    def display(self):
        p = self.host.psbt_parser
        self.start_frame("Sign transaction?")
        self.label(9,40,"Test signer  " + self.host.psbt_seed.get_fingerprint(),15,AMBER)
        self.label(9,65,f"Send  {self.amount(p.spend_amount)}")
        self.label(9,86,f"Burn  {self.amount(p.burn_amount)}")
        self.label(9,107,f"Fee    {self.amount(p.fee_amount)}",14,RED if p.is_high_fee else "white")
        notice, color = "Only sign public test transactions.", AMBER
        if p.is_multisig:
            if p.verified_multisig_descriptor is not None:
                notice = "Multisig / descriptor verified"
            elif p.change_amount:
                notice, color = "Multisig / descriptor check skipped", RED
            else:
                notice = "Multisig / no change"
        self.label(9,130,notice,13,color)
        self.label(160,157,"Esc Back     Q Cancel     S Sign",13,"white","mm")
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


class CancelTransaction(Exception):
    pass


class QRDisplayScreen(Screen):
    def display(self):
        encoder = self.options["qr_encoder"]
        deadline = time.monotonic() + self.host.app.timeout
        paused = False
        frame = encoder.next_part()
        while True:
            code = qr(frame,170)
            self.image = Image.new("RGB",(320,170))
            self.draw = ImageDraw.Draw(self.image)
            self.draw.rectangle((0,0,169,169),fill="white")
            self.image.paste(code, ((170-code.width)//2,(170-code.height)//2))
            self.label(178,21,"Multisig PSBT" if self.host.psbt_parser.is_multisig else "Signed PSBT",15,AMBER)
            self.label(178,52,"Scan to wallet",13)
            self.label(178,77,"UR / PSBT",13)
            self.label(178,116,"8 Resume" if paused else "8 Pause",13)
            self.label(178,147,"Esc Home",13)
            self.host.display.show(self.image)
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError
            key = self.host.keyboard.next(left if paused else min(.28,left))
            if key in ("back","ok"):
                return
            if key == "8":
                paused = not paused
            if not paused:
                frame = encoder.next_part()
