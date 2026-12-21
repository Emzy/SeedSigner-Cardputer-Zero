"""Public screen interface used by the unmodified ScanInvalidQRTypeView."""
from probe.wallet_ui import Screen
from probe.optics import font


class WarningScreen(Screen):
    def display(self):
        opts = self.options
        rows = [""]
        face = font(13)
        for word in opts["text"].split():
            candidate = (rows[-1] + " " + word).strip()
            if face.getlength(candidate) > 296:
                rows.append(word)
            else:
                rows[-1] = candidate
        return self.select(opts["status_headline"] or opts["title"],
                           [b.button_label for b in opts["button_data"]], rows)
