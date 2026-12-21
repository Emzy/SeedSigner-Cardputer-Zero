"""Upstream icon identifiers retained in SeedSigner view options."""
class FontAwesomeIconConstants:
    DICE = "dice"
    CAMERA = "camera"
    KEYBOARD = "\uf11c"


class SeedSignerIconConstants:
    SCAN, SEEDS, TOOLS, SETTINGS = "\ue900\ue901\ue903\ue902"
    RESTART, POWER = "restart", "power"
    PLUS = "+"
    CHEVRON_RIGHT = ">"
    ERROR = "!"
    FINGERPRINT = "\ue91a"
    INFO = "\ue912"
    WARNING = "\ue914"
    QRCODE = "\ue920"


class GUIConstants:
    get_button_font_name = staticmethod(lambda language: None)
    get_button_font_size = staticmethod(lambda language: 15)
    INFO_COLOR = "#409CFF"
