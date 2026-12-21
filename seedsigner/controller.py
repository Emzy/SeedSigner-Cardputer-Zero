"""CardputerZero host for the unmodified SeedSigner view classes."""
from contextvars import ContextVar
from .views.redirects import Redirects
from .models.settings_definition import SettingsConstants as C

active = ContextVar("active_wallet_flow")


class Settings:
    # Upstream verification requests the active network before starting its worker.
    get_instance = staticmethod(active.get)


class View(Redirects):
    canvas_width, canvas_height = 320, 170

    def __init__(self):
        self.controller = active.get()
        self.settings = self.controller

    def __post_init__(self):
        View.__init__(self)

    def run_screen(self, screen, **kwargs):
        if hasattr(self, "addr_verification_thread"):
            kwargs["worker"] = self.addr_verification_thread
        if self.controller.confirming_backup and "decoder" in kwargs:
            kwargs["confirming_backup"] = True
        if hasattr(self, "settings_entry"):
            kwargs["entry"] = self.settings_entry
        self.screen = screen(**kwargs)
        return self.screen.display()


class Controller:
    FLOW__VERIFY_MULTISIG_ADDR = "multisig_addr"
    FLOW__VERIFY_SINGLESIG_ADDR = "singlesig_addr"
    FLOW__SIGN_MESSAGE = "sign_message"
    FLOW__PSBT = "psbt"
    FLOW__ADDRESS_EXPLORER = "address_explorer"

    def __init__(self, app, display, keyboard):
        self.app = app
        self.storage = app.storage
        self.settings = self
        self.camera = None
        self.image_entropy_preview_frames = self.image_entropy_final_image = None
        self.display = display
        self.keyboard = keyboard
        self.resume_main_flow = None
        self.address_explorer_data = None
        self.sign_message_data = None
        self.back_stack = []
        self.confirming_backup = False
        self.multisig = False
        self.multisig_wallet_descriptor = self.unverified_address = None
        self.psbt = self.psbt_seed = self.psbt_parser = None

    def reset_screensaver_timeout(self):
        # The next screen starts a new inactivity timer in Keyboard.next().
        self.keyboard.pending.clear()

    def get_value(self, key):
        value = self.app.settings.get_value(key)
        if key == C.SETTING__SCRIPT_TYPES and self.resume_main_flow == self.FLOW__ADDRESS_EXPLORER:
            # 0.8.8 explicitly lacks address generation for arbitrary paths.
            return [script for script in value if script != C.CUSTOM_DERIVATION]
        if key == C.SETTING__SCRIPT_TYPES and self.multisig:
            return [script for script in value if script != C.TAPROOT]
        return value

    def set_value(self, attr_name, value):
        self.app.settings.set_value(attr_name, value)

    def update(self, changes):
        self.app.settings.update(changes)

    def get_value_display_name(self, key):
        return self.app.settings.get_value_display_name(key)

    def get_multiselect_value_display_names(self, key):
        return self.app.settings.get_multiselect_value_display_names(key)

    def run(self, action):
        from .views.view import Destination, BackStackView, MainMenuView
        from .views.seed_views import SeedOptionsView, SeedFinalizeView
        from .views.seed_views import SeedAddPassphraseView, SeedExportXpubScriptTypeView, SeedExportXpubSigTypeView
        from .views.view import ErrorView, NotYetImplementedView, NetworkMismatchErrorView, OptionDisabledView
        from .views.seed_views import SeedElectrumMnemonicStartView, SeedExportXpubCustomDerivationView
        from probe.app import Page
        from .views.settings_views import SettingsMenuView, SettingsIngestSettingsQRView
        from .gui.screens.settings_screens import DeviceControls, review_settings
        # Legacy callers used "psbt" for the Home scanner.
        if action == "psbt":
            action = "scan_qr"
        if action == "settings":
            from copy import deepcopy
            before_edit = deepcopy(self.app.settings)
            dest = Destination(SettingsMenuView)
        elif action in ("scan_qr", "seed_psbt", "sign_message"):
            from .views.scan_views import ScanPSBTView, ScanSeedQRView, ScanView
            from .views.seed_views import SeedSignMessageConfirmMessageView, SeedSignMessageStartView
            from probe.message_ui import MessageScan
            from .views.seed_views import SeedMnemonicEntryView
            from .views.psbt_views import PSBTOverviewView, PSBTSelectSeedView
            if action == "seed_psbt":
                self.psbt_seed = self.storage.seeds[self.app.selected]
                dest = Destination(ScanPSBTView)
            elif action == "sign_message":
                self.sign_message_data = dict(seed=self.storage.seeds[self.app.selected])
                self.resume_main_flow = self.FLOW__SIGN_MESSAGE
                dest = Destination(MessageScan)
            else:
                from .views.seed_views import AddressVerificationStartView, SeedAddressVerificationView
                dest = Destination(ScanView)
        elif action == "electrum":
            dest = Destination(SeedElectrumMnemonicStartView)
        elif action == "bip85":
            from .views.seed_views import SeedBIP85SelectNumWordsView
            dest = Destination(SeedBIP85SelectNumWordsView,dict(seed=self.storage.seeds[self.app.selected]))
        elif action in ("address_explorer", "verify_address"):
            from .views.tools_views import ToolsAddressExplorerSelectSourceView
            from .views.scan_views import ScanAddressView, ScanView, ScanSeedQRView
            from .views.seed_views import SeedMnemonicEntryView, SeedAddressVerificationView, MultisigWalletDescriptorView
            dest = Destination(ScanAddressView if action == "verify_address" else ToolsAddressExplorerSelectSourceView)
        elif action in ("camera_seed","dice_seed","final_word"):
            from .views import tools_views
            dest = Destination({
                "camera_seed": tools_views.ToolsImageEntropyLivePreviewView,
                "dice_seed": tools_views.ToolsDiceEntropyMnemonicLengthView,
                "final_word": tools_views.ToolsCalcFinalWordNumWordsView,
            }[action])
        elif action == "backup":
            self.confirming_backup = True
            from .views.seed_views import SeedBackupView
            dest = Destination(SeedBackupView, dict(seed=self.storage.seeds[self.app.selected]))
        elif action == "descriptor":
            from .views.scan_views import ScanWalletDescriptorView
            dest = Destination(ScanWalletDescriptorView)
        elif action == "passphrase":
            dest = Destination(SeedAddPassphraseView)
        else:
            seed = self.storage.seeds[self.app.selected]
            if action == "explore":
                self.resume_main_flow = self.FLOW__ADDRESS_EXPLORER
                dest = Destination(SeedExportXpubScriptTypeView, dict(seed=seed, sig_type=C.SINGLE_SIG))
            else:
                dest = Destination(SeedExportXpubSigTypeView, dict(seed=seed))
        token = active.set(self)
        try:
            while True:
                if action == "scan_qr" and dest.View_cls == AddressVerificationStartView:
                    # Reuse the same seed-loading continuation as Tools > Verify address.
                    action = "verify_address"
                if dest.View_cls == NetworkMismatchErrorView:
                    from .gui.screens.psbt_screens import UnsupportedTransaction
                    raise UnsupportedTransaction("Network mismatch. Check Network in Settings before scanning again.")
                if dest.View_cls == OptionDisabledView:
                    from .gui.screens.psbt_screens import UnsupportedTransaction
                    raise UnsupportedTransaction("Option disabled. Check Advanced settings.")
                if dest.View_cls in (ErrorView, NotYetImplementedView):
                    from .gui.screens.psbt_screens import UnsupportedTransaction
                    raise UnsupportedTransaction((dest.view_args or {}).get("text", "Unsupported QR type."))
                if dest.View_cls == SeedFinalizeView:
                    if action in ("electrum","scan_qr","camera_seed","dice_seed","final_word"):
                        self.app.pending_fp = self.storage.pending_seed.get_fingerprint(self.app.network)
                        self.app.push("Finalize")
                    else:
                        self.app.page.index = 0
                    return
                if dest.View_cls == SeedOptionsView:
                    self.app.show_seed(dest.view_args["seed"])
                    return
                if dest.View_cls == MainMenuView:
                    self.app.pages = [Page("Home")]
                    return
                if dest.View_cls == BackStackView:
                    if not self.back_stack:
                        return
                    dest = self.back_stack.pop()
                electrum_entry = dest.View_cls == SeedElectrumMnemonicStartView
                if action in ("scan_qr", "seed_psbt", "sign_message"):
                    if dest.View_cls == SeedSignMessageStartView:
                        self.back_stack.clear()
                    if self.sign_message_data is not None and dest.View_cls in (ScanView, SeedMnemonicEntryView, SeedElectrumMnemonicStartView):
                        from probe.transaction import load_signer
                        seed = load_signer(self, dest.View_cls == ScanView, electrum_entry)
                        if seed is None:
                            dest = Destination(BackStackView)
                        else:
                            self.sign_message_data["seed"] = seed
                            dest = Destination(SeedSignMessageConfirmMessageView)
                        continue
                    if dest.View_cls == PSBTSelectSeedView and not self.psbt:
                        raise ValueError("Invalid PSBT")
                    if dest.View_cls in (ScanSeedQRView, SeedMnemonicEntryView, SeedElectrumMnemonicStartView):
                        from probe.transaction import load_signer
                        self.psbt_seed = load_signer(self, dest.View_cls == ScanSeedQRView, electrum_entry)
                        self.back_stack.clear()
                        dest = Destination(PSBTOverviewView if self.psbt_seed else PSBTSelectSeedView)
                        continue
                elif action in ("address_explorer", "verify_address"):
                    # The upstream view clears the resume flag on entry to the explorer.
                    # Restore its return button when Esc revisits the descriptor.
                    if action == "address_explorer" and dest.View_cls == MultisigWalletDescriptorView:
                        self.resume_main_flow = self.FLOW__ADDRESS_EXPLORER
                    if dest.View_cls in (ScanView, ScanSeedQRView, SeedMnemonicEntryView, SeedElectrumMnemonicStartView):
                        from probe.transaction import load_signer
                        seed = load_signer(self, dest.View_cls in (ScanView, ScanSeedQRView), electrum_entry)
                        if seed is None:
                            dest = Destination(BackStackView)
                        elif action == "verify_address":
                            dest = Destination(SeedAddressVerificationView, dict(seed=seed))
                        else:
                            dest = Destination(SeedExportXpubScriptTypeView, dict(seed=seed, sig_type=C.SINGLE_SIG))
                        continue
                self.multisig = (dest.view_args or {}).get("sig_type") == C.MULTISIG
                if dest.View_cls == SettingsIngestSettingsQRView:
                    if not review_settings(self.app.settings, dest.view_args["data"]):
                        return
                if dest.View_cls == SeedExportXpubScriptTypeView and not dest.view_args["seed"].script_override:
                    scripts = self.get_value(C.SETTING__SCRIPT_TYPES)
                    if not scripts:
                        from probe.wallet_ui import WarningScreen
                        WarningScreen(title="Script types", text="Enable a compatible script type in Advanced settings.").display()
                        return
                    if scripts == [C.CUSTOM_DERIVATION]:
                        # The upstream single-option shortcut would skip path entry.
                        dest = Destination(SeedExportXpubCustomDerivationView,
                                           dict(dest.view_args, script_type=C.CUSTOM_DERIVATION))
                if action == "backup":
                    from .views.seed_views import SeedTranscribeSeedQRWarningView, SeedTranscribeSeedQRFormatView
                    if (dest.View_cls == SeedTranscribeSeedQRWarningView
                            and self.get_value(C.SETTING__COMPACT_SEEDQR) == C.OPTION__DISABLED
                            and len(dest.view_args["seed"].mnemonic_list) == 24):
                        # Upstream's standard-only shortcut assumes twelve words.
                        dest.view_args["num_modules"] = SeedTranscribeSeedQRFormatView.STANDARD_24.return_data
                following = dest.run()
                if action == "scan_qr" and dest.View_cls == ScanView:
                    from .gui.screens.scan_screens import confirm_compact_seed
                    if not confirm_compact_seed(dest.view.decoder):
                        return
                # Release screen/encoder references. History only needs constructor arguments.
                del dest.view
                if (action in ("scan_qr","sign_message") and dest.View_cls == SeedSignMessageConfirmMessageView
                        and self.sign_message_data is None):
                    # Upstream clears the request on Back from page one.
                    return
                if following.clear_history:
                    self.back_stack.clear()
                elif following.View_cls == BackStackView and following.skip_current_view:
                    # Upstream pops the current view before navigating back. Our
                    # history already excludes it, so also skip the previous entry.
                    if self.back_stack:
                        self.back_stack.pop()
                elif (not electrum_entry and action not in ("passphrase","settings") and not following.skip_current_view
                        and following.View_cls != BackStackView):
                    self.back_stack.append(dest)
                dest = following
        except TimeoutError:
            if action == "settings":
                # Multiselect can temporarily be empty before upstream validates Back.
                for key in (C.SETTING__SCRIPT_TYPES, C.SETTING__SIG_TYPES, C.SETTING__XPUB_QR_FORMAT):
                    if not self.get_value(key):
                        self.set_value(key, before_edit.get_value(key))
            raise
        except DeviceControls:
            self.app.pages = [Page("Home",3), Page("Settings")]
        finally:
            self.back_stack.clear()
            self.address_explorer_data = None
            self.multisig_wallet_descriptor = self.unverified_address = None
            self.psbt = self.psbt_seed = self.psbt_parser = None
            self.confirming_backup = False
            self.sign_message_data = None
            self.resume_main_flow = None
            self.image_entropy_preview_frames = self.image_entropy_final_image = None
            active.reset(token)
            if action in ("electrum","scan_qr","camera_seed","dice_seed","final_word") and self.app.page.name != "Finalize":
                self.app.clear_entry()
            if self.camera is not None:
                self.camera.stop_video_stream_mode()
                self.camera = None
