"""CardputerZero screen adapters for upstream menu views."""
from .app import Page, render, MENU_KEYS
from .wallet_ui import Screen, ButtonListScreen as ListScreen, lines
from .optics import font
from seedsigner.models.settings_definition import SettingsConstants as C


class RestartView:
    """Destination marker for a launcher-local restart."""


class PowerOffView:
    """Destination marker for closing the app."""


class LargeButtonScreen(Screen):
    def display(self):
        return self.select("SeedSigner Lab", ["Restart app","Exit to launcher"],
                           ["Both actions clear all loaded seeds."])


class ExitApp(Exception): pass
class DiscardPending(Exception): pass
class Examples(Exception): pass
class Diagnostics(Exception): pass


class MainMenuScreen(Screen):
    def display(self):
        app = self.host.app
        app.pages = [Page("Home")]
        while True:
            self.host.display.show(render(app, self.options["button_data"]))
            key = self.host.keyboard.next(app.timeout)
            if key is None:
                raise TimeoutError
            if key == "back":
                if not app.storage.seeds or self.select("Exit app?", ["Keep working","Clear seeds and exit"]) == 1:
                    raise ExitApp
            elif key == "8":
                from seedsigner.gui.screens.screen import RET_CODE__POWER_BUTTON
                return RET_CODE__POWER_BUTTON
            elif key in ("4","5","6","7"):
                return int(key)-4
            elif key == "ok":
                return app.page.index
            elif MENU_KEYS.get(key,key) in ("left","right","up","down","next"):
                app.handle(key)


class ButtonListScreen(ListScreen):
    def wait(self, footer):
        title = self.options["title"]
        extra = {"Load a Seed":"8 Examples", "Tools":"8 Lab"}.get(title)
        if extra:
            footer = "ZXCF Move   Enter   " + extra + "   Esc Back"
        key = super().wait(footer)
        if extra and key == "8":
            raise Examples if title == "Load a Seed" else Diagnostics
        return key

    def display(self):
        if self.options["title"] == "Tools":
            labels = [b.button_label for b in self.options["button_data"]]
            labels[:2] = ["New seed from camera","New seed from dice"]
            return self.select("Tools",labels)
        return super().display()


class SeedOptionsScreen(Screen):
    def display(self):
        return self.select("Seed " + self.options["fingerprint"],
                           [b.button_label for b in self.options["button_data"]])


class SeedFinalizeScreen(Screen):
    def display(self):
        from seedsigner.models.seed import ElectrumSeed
        seed = self.host.storage.pending_seed
        kind = "Electrum" if isinstance(seed,ElectrumSeed) else "BIP39"
        info = [f'{self.options["fingerprint"]}    {len(seed.mnemonic_list)} words    {kind}']
        required = self.host.get_value(C.SETTING__PASSPHRASE) == C.OPTION__REQUIRED
        buttons = self.options["button_data"][int(required):]
        selected = self.select("Finalize", [b.button_label for b in buttons],info)
        if selected >= len(buttons):
            raise DiscardPending
        return selected + int(required)


class ErrorScreen(Screen):
    def display(self):
        d = self.options
        rows = []
        face = font(13)
        for field in (d.get("status_headline"), d.get("text")):
            for line in (field or "").splitlines():
                current = ""
                for word in line.split():
                    candidate = (current + " " + word).strip()
                    if face.getlength(candidate) > 295:
                        if current:
                            rows.append(current)
                        *parts, current = lines(word,295,13)
                        rows.extend(parts)
                    else:
                        current = candidate
                rows.append(current)
        for i in range(0,len(rows)-5,5):
            self.select(d["title"],["Next"],rows[i:i+5],back=False)
        last = max(0,(len(rows)-1)//5*5)
        return self.select(d["title"],[b.button_label or "Home" for b in d["button_data"]],
                           rows[last:],back=d.get("show_back_button",True))


WarningScreen = ErrorScreen
