"""CardputerZero LCD and keyboard adapters for SeedSigner settings views."""
from types import SimpleNamespace
from probe.settings import FIXED
from seedsigner.models.settings import InvalidSettingsQRData
from .psbt_screens import Review, CancelTransaction
from .screen import RET_CODE__BACK_BUTTON as BACK


class DeviceControls(Exception):
    """Leave the upstream menu for CardputerZero session controls."""


class SettingsScreen(Review):
    def info(self, title, rows):
        try:
            return self.pages(title, rows, last="Return")
        except CancelTransaction:
            return BACK


class ButtonListScreen(SettingsScreen):
    def wait(self, footer):
        if self.options["title"] == "Settings":
            key = super().wait("ZXCF Move   Enter   8 Device   Esc Back")
            if key == "8":
                raise DeviceControls
            return key
        return super().wait(footer)

    def display(self):
        self.buttons = [SimpleNamespace(scroll_y=0)]
        labels = [b.button_label + ("  >" if b.right_icon_name else "")
                  for b in self.options["button_data"]]
        return self.select(self.options["title"], labels, index=self.options["selected_button"])


class SettingsEntryUpdateSelectionScreen(SettingsScreen):
    def wait(self, footer):
        if self.options.get("help_text") and not self.showing_help:
            key = super().wait("ZXCF Move   Enter   8 Help   Esc Back")
            if key == "8":
                self.showing_help = True
                self.info(self.options["display_name"], [self.options["help_text"]])
                self.showing_help = False
                return ""
            return key
        return super().wait(footer)

    def display(self):
        d = self.options
        self.showing_help = False
        key = d["entry"].attr_name if "entry" in d else "locale"
        if key in FIXED:
            self.showing_help = True
            self.info(d["display_name"], [FIXED[key]])
            return BACK
        labels = [("[x] " if i in d["checked_buttons"] else "[ ] ") + b.button_label
                  for i,b in enumerate(d["button_data"])]
        return self.select(d["display_name"], labels, index=d["selected_button"])


def review_settings(settings, data):
    screen = SettingsScreen()
    try:
        rows = settings.review(data)
    except (ValueError, TypeError, IndexError, InvalidSettingsQRData):
        screen.info("Settings QR", ["Invalid or unsupported profile.", "Settings unchanged."])
        return False
    try:
        if screen.pages("Review settings", rows, last="Continue") == BACK:
            return False
    except CancelTransaction:
        return False
    return screen.select("Apply Settings QR?", ["Cancel", "Apply to session"]) == 1


class SettingsQRConfirmationScreen(SettingsScreen):
    def display(self):
        self.info(self.options["title"], [self.options["config_name"] or "", self.options["status_message"]])


class IOTestScreen(SettingsScreen):
    def display(self):
        key = "Press a key"
        while key != "back":
            self.start_frame("I/O test")
            self.label(160,80,key,20,anchor="mm")
            key = self.wait("Esc Back")


class DonateScreen(SettingsScreen):
    def display(self):
        self.info("Donate", ["SeedSigner is community funded.", "seedsigner.com"])


class VersionScreen(SettingsScreen):
    def display(self):
        self.info("Version", [self.options[k] for k in ("version_name","version_fork","short_commit_hash")])
