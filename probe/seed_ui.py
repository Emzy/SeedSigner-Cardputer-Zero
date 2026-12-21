"""CardputerZero keyboard and LCD adapters for SeedSigner's seed tools."""
from seedsigner.controller import Controller, active
from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON as BACK
from .wallet_ui import Screen, WarningScreen, ORANGE


class CancelGeneration(Exception):
    pass


def run_generation(app,display,keyboard,action):
    host = Controller(app,display,keyboard)
    try:
        host.run(action)
    except CancelGeneration:
        app.clear_entry()
    except TimeoutError:
        raise
    except Exception:
        # Never pass camera contents, words or input sequences to the journal.
        app.clear_entry()
        token = active.set(host)
        try:
            WarningScreen(title="Seed tools", text="Unable to finish. Pending data cleared.").display()
        finally:
            active.reset(token)


class ToolsDiceEntropyEntryScreen(Screen):
    alphabet = "123456"
    title = "Dice roll"
    hint = "Type each result from 1 to 6."

    def display(self):
        total = self.options["return_after_n_chars"]
        digits = ""
        while len(digits) < total:
            self.start_frame(f"{self.title} {len(digits)+1}/{total}")
            self.label(10,41,self.hint,14,ORANGE)
            self.draw.rectangle((10,60,309,65),fill="#333333")
            if digits:
                self.draw.rectangle((10,60,9+300*len(digits)//total,65),fill=ORANGE)
            self.label(10,90,"Most recent entries",13)
            self.label(10,120," ".join(digits[-12:]) or "—",17,ORANGE)
            key = self.wait("Backspace Undo     Esc Cancel")
            if key == "back":
                return BACK
            if key == "delete":
                digits = digits[:-1]
            elif len(key)==1 and key in self.alphabet:
                digits += key
        return digits


class ToolsCoinFlipEntryScreen(ToolsDiceEntropyEntryScreen):
    alphabet = "10"
    title = "Coin flip"
    hint = "Heads = 1       Tails = 0"


class ToolsCalcFinalWordFinalizePromptScreen(Screen):
    def display(self):
        d = self.options
        return self.select("Build final word",[b.button_label for b in d["button_data"]],
                           [f"Word {d['mnemonic_length']} needs {d['num_entropy_bits']} bits + checksum."])


class ToolsCalcFinalWordScreen(Screen):
    def display(self):
        d = self.options
        while True:
            self.start_frame(d["title"])
            self.label(10,40,"Input    "+(d["selected_final_word"] or "bits"))
            self.label(10,63,"Selected bits    "+d["selected_final_bits"])
            self.label(10,86,"Checksum       "+d["checksum_bits"])
            self.label(10,123,"Final word    "+d["actual_final_word"],18,ORANGE)
            key = self.wait("Esc Back     Enter Next")
            if key == "back":
                return BACK
            if key == "ok":
                return 0


class ToolsCalcFinalWordDoneScreen(Screen):
    def display(self):
        d = self.options
        return self.select("Final word",[b.button_label for b in d["button_data"]],
                           [f"Word {d['mnemonic_word_length']}     {d['final_word']}", "Fingerprint     "+d["fingerprint"]])
