"""Bridge transaction views to the existing keyboard seed-entry screens."""
import time

from seedsigner.controller import Controller
from seedsigner.gui.screens.psbt_screens import CancelTransaction, UnsupportedTransaction
from .app import Page, render
from .device import scan_camera
from .optics import font
from PIL import Image, ImageDraw


def load_signer(host, scan, electrum=False):
    app = host.app
    previous, selected = app.pages, app.selected
    app.pages = [Page("Home"), Page("Load a Seed")]
    try:
        if electrum:
            Controller(app,host.display,host.keyboard).run("electrum")
        elif scan:
            app.seedqr(scan_camera(host.display,host.keyboard,time.monotonic()+app.timeout,seed=True, rotation=app.settings.get_value("camera_rotation")))
        else:
            # PSBTSelectSeedView has already initialized the pending mnemonic.
            app.position, app.prefix = 0, ""
            app.push("Enter words")
        while app.page.name not in ("Load a Seed", "Home"):
            if app.page.name == "Seed options":
                return app.storage.seeds[app.selected]
            host.display.show(render(app))
            key = host.keyboard.next(app.timeout)
            if key is None:
                raise TimeoutError
            action = app.handle(key)
            if action == "passphrase":
                Controller(app,host.display,host.keyboard).run(action)
            elif action == "seedqr":
                app.seedqr(scan_camera(host.display,host.keyboard,time.monotonic()+app.timeout,seed=True, rotation=app.settings.get_value("camera_rotation")))
        return None
    finally:
        app.clear_entry()
        app.pages, app.selected = previous, selected


def run_transaction(app, display, keyboard, action):
    try:
        Controller(app,display,keyboard).run(action)
        return
    except CancelTransaction:
        message = "Cancelled."
    except UnsupportedTransaction as error:
        message = str(error)
    except TimeoutError:
        raise
    except Exception:
        # Never forward QR contents or parser exceptions to the shell journal.
        message = "Invalid or unsupported QR, or camera unavailable."
    app.pages = [Page("Home")]
    image = Image.new("RGB",(320,170))
    draw = ImageDraw.Draw(image)
    title = "Signing cancelled" if message == "Cancelled." else "Scan closed"
    draw.text((10,10),title,font=font(18),fill="#ff9900")
    from .wallet_ui import lines
    for i, part in enumerate(lines(message,295,14)):
        draw.text((10,50+20*i),part,font=font(14),fill="white")
    draw.text((10,141),"Enter / Esc    Home",font=font(14),fill="white")
    display.show(image)
    if keyboard.next(app.timeout) is None:
        raise TimeoutError
