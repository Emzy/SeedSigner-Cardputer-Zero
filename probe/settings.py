"""CardputerZero session boundary for SeedSigner's settings model."""
from copy import deepcopy
from seedsigner.models.settings import Settings, SettingsDefinition, SettingsConstants as C

FIXED = {
    "persistent_settings": "Session only. SD saving unavailable.",
    "microsd_toast_timer": "No SD notification service.",
    "partner_logos": "No partner splash screens.",
    "display_config": "Fixed CardputerZero 320 x 170 LCD.",
    "color_inverted": "LCD inversion unavailable.",
    "qr_brightness_tips": "No brightness control in this build.",
}


class SessionSettings(Settings):
    def __init__(self):
        self._data = deepcopy(SettingsDefinition.get_defaults())
        # Preserve the port's initial choices until a profile replaces them.
        self._data.update(bip85_child_seeds="E", message_signing="E",
                          script_types=[C.NATIVE_SEGWIT,C.NESTED_SEGWIT,C.LEGACY_P2PKH,C.TAPROOT],
                          xpub_qr=[code for code, _ in C.ALL_XPUB_QR_FORMATS],
                          persistent_settings="D", denomination="sats")

    def save(self):
        pass

    def load_locale(self):
        pass  # Only the bundled English strings are available.

    def set_value(self, attr_name, value):
        # In particular, never enter upstream's settings.json deletion branch.
        if attr_name in FIXED:
            return
        super().set_value(attr_name, value)
        if attr_name == C.SETTING__XPUB_QR_FORMAT:
            self.order_formats()

    def update(self, new_settings):
        previous = self._data
        self._data = deepcopy(previous)
        try:
            super().update(new_settings)
            # Match display labels to the order used in SeedExportXpubQRFormatView.
            self.order_formats()
        except Exception:
            self._data = previous
            raise

    def order_formats(self):
        formats = self.get_value(C.SETTING__XPUB_QR_FORMAT)
        self._data[C.SETTING__XPUB_QR_FORMAT] = [v for v,_ in C.ALL_XPUB_QR_FORMATS if v in formats]

    def review(self, data):
        name, changes = Settings.parse_settingsqr(data)
        if not changes or (name and (not name.isascii() or not name.isprintable() or len(name)>64)):
            raise ValueError("Invalid profile")
        preview = deepcopy(self)
        rows = ["Profile   " + (name or "Unnamed"), "Omitted options reset to defaults."]
        for key, value in changes.items():
            entry = SettingsDefinition.get_settings_entry(key)
            if isinstance(value, list) and (entry.type != C.TYPE__MULTISELECT or len(set(value)) != len(value)):
                raise ValueError("Invalid selection")
            if key in FIXED and value != self.get_value(key):
                if key == C.SETTING__DISPLAY_CONFIGURATION:
                    raise ValueError("Unsupported display")
                rows.append("Ignored   " + entry.display_name)
        preview.update(changes)
        for key in self._data:
            if self.get_value(key) == preview.get_value(key):
                continue
            entry = SettingsDefinition.get_settings_entry(key)
            if entry.type == C.TYPE__MULTISELECT:
                label = ", ".join(preview.get_multiselect_value_display_names(key))
            else:
                label = str(preview.get_value_display_name(key))
            rows.append(entry.display_name + "   " + label)
        return rows
