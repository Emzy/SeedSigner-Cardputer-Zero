"""Provide the LCD and fresh-key interface used by SeedSigner's camera screens."""
import time
from threading import Lock
from PIL import Image, ImageDraw
from seedsigner.controller import active
from .device import remaining
from .optics import font


class GUIConstants:
    EDGE_PADDING, BUTTON_HEIGHT, COMPONENT_PADDING = 8, 26, 6
    BACKGROUND_COLOR, BODY_FONT_COLOR = "black", "white"
    ACCENT_COLOR, GREEN_INDICATOR_COLOR, INACTIVE_COLOR = "#ff9900", "#43c780", "#555555"

    @staticmethod
    def get_body_font_name():
        return "default"

    @staticmethod
    def get_button_font_size():
        return 14


class Fonts:
    @staticmethod
    def get_font(name, size):
        return font(size)


class HardwareButtonsConstants:
    KEY_LEFT = "back"
    KEY_RIGHT = "right"
    KEYS__ANYCLICK = ["ok"," "]


class Inputs:
    def __init__(self, host):
        self.keyboard = host.keyboard
        self.deadline = time.monotonic() + host.app.timeout
        self.event = None
        self.armed = False

    def check_for_low(self, keys):
        remaining(self.deadline)
        # evdev emits one action per press and ignores repeated key-down events.
        if keys == HardwareButtonsConstants.KEY_LEFT:
            self.event = self.keyboard.next(0)
            return self.event in ("back", "z", "left")
        if not self.armed:
            self.keyboard.discard_buffered()
            self.event = None
            self.armed = True
        return self.event in keys

    def update_last_input_time(self):
        self.event = None

    def wait_for(self, keys):
        while True:
            key = self.keyboard.next(remaining(self.deadline))
            if key is None:
                raise TimeoutError
            key = {"z":"back","c":"right"}.get(key,key)
            if key in keys:
                return key


class Renderer:
    canvas_width, canvas_height = 320,170

    def __init__(self, display):
        self.lock = Lock()
        self.display = display
        self.canvas = Image.new("RGB",(self.canvas_width,self.canvas_height))
        self.draw = ImageDraw.Draw(self.canvas)

    def show_image(self):
        self.display.show(self.canvas.copy())


class BaseScreen:
    canvas_width, canvas_height = 320,170

    def __post_init__(self):
        host = active.get()
        self.renderer = Renderer(host.display)
        self.hw_inputs = Inputs(host)

    def display(self):
        return self._run()
