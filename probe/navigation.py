"""Launcher lifecycle and hardware hooks for the copied SeedSigner controller loop."""
import time
from copy import deepcopy

from seedsigner.controller import Controller, active
from seedsigner.navigation import Navigation
from seedsigner.models.settings_definition import SettingsConstants as C
from seedsigner.models.seed import InvalidSeedException
from seedsigner.views import seed_views as seeds, scan_views as scans, tools_views as tools
from seedsigner.views.view import (Destination, MainMenuView, ErrorView,
                                   UnhandledExceptionView, CameraConnectionErrorView)
from seedsigner.views.settings_views import SettingsIngestSettingsQRView, SettingsMenuView
from seedsigner.gui.screens.settings_screens import DeviceControls, review_settings
from seedsigner.gui.screens.scan_screens import confirm_compact_seed
from seedsigner.gui.screens.psbt_screens import CancelTransaction, UnsupportedTransaction
from .app import Page, render
from .menu_ui import ExitApp, Examples, Diagnostics, DiscardPending, RestartView, PowerOffView
from .seed_ui import CancelGeneration
from .wallet_ui import Screen


class MenuController(Navigation, Controller):
    def _device_controls(self):
        app = self.app
        app.pages = [Page("Home"),Page("Settings")]
        while app.page.name != "Home":
            self.display.show(render(app))
            event = self.keyboard.next(app.timeout)
            if event is None:
                raise TimeoutError
            app.handle(event)
        if app.storage is not self.storage:
            self.storage = app.storage
            return Destination(MainMenuView)
        return Destination(SettingsMenuView, clear_history=True)

    def _lab(self):
        from .device import show_tool
        while True:
            choice = Screen().select("Lab tools", ["Animated PSBT", "Static QR", "LCD color check",
                                                    "QR loopback", "Scan multisig descriptor"])
            if choice == 4:
                return Destination(scans.ScanWalletDescriptorView)
            if choice > 4:
                break
            show_tool(self.display,self.keyboard,("animated","static","colors","scan")[choice],
                      time.monotonic()+self.app.timeout,self.get_value("camera_rotation"))
        return Destination(tools.ToolsMenuView,skip_current_view=True)

    def _execute(self, dest):
        view = dest.View_cls
        args = dest.view_args or {}
        self.multisig = args.get("sig_type") == C.MULTISIG
        self.confirming_backup = view == seeds.SeedTranscribeSeedQRConfirmScanView
        if view == PowerOffView:
            raise ExitApp
        if view == RestartView:
            from .settings import SessionSettings
            self.app.reset()
            self.app.timeout = 120
            self.app.settings = SessionSettings()
            self.storage = self.app.storage
            return Destination(MainMenuView)
        if view == MainMenuView:
            self.app.clear_entry()
            self.app.selected = None
            if self.camera is not None:
                self.camera.stop_video_stream_mode()
                self.camera = None
        elif view == seeds.SeedOptionsView:
            self.app.selected = self.storage.seeds.index(args["seed"])
        elif view == SettingsIngestSettingsQRView:
            if not review_settings(self.app.settings,args["data"]):
                return Destination(MainMenuView)
        elif view == seeds.SeedExportXpubScriptTypeView and not args["seed"].script_override:
            scripts = self.get_value(C.SETTING__SCRIPT_TYPES)
            if not scripts:
                return Destination(ErrorView,dict(text="Enable a compatible script type in Advanced settings."))
            if scripts == [C.CUSTOM_DERIVATION]:
                return Destination(seeds.SeedExportXpubCustomDerivationView,
                                   dict(args,script_type=C.CUSTOM_DERIVATION),skip_current_view=True)
        elif (view == seeds.SeedTranscribeSeedQRWarningView
              and self.get_value(C.SETTING__COMPACT_SEEDQR) == C.OPTION__DISABLED
              and len(args["seed"].mnemonic_list) == 24):
            args["num_modules"] = seeds.SeedTranscribeSeedQRFormatView.STANDARD_24.return_data

        # Preserve dedicated scanner restrictions when upstream requests a generic scan.
        if view == scans.ScanView and self.resume_main_flow:
            if self.resume_main_flow == self.FLOW__SIGN_MESSAGE and self.sign_message_data.get("seed"):
                from .message_ui import MessageScan
                return Destination(MessageScan,skip_current_view=True)
            return Destination(scans.ScanSeedQRView,skip_current_view=True)

        following = dest.run()
        if view == scans.ScanView and not confirm_compact_seed(dest.view.decoder):
            return Destination(MainMenuView)
        return following

    def run_destination(self, dest):
        try:
            return self._execute(dest)
        except Examples:
            index = Screen().select("Public examples",["12 words / zero entropy","24 words / zero entropy"])
            if index not in (0,1):
                return Destination(seeds.LoadSeedView,skip_current_view=True)
            from embit import bip39
            from seedsigner.models.seed import Seed
            self.storage.set_pending_seed(Seed(bip39.mnemonic_from_bytes(bytes((16,32)[index])).split()))
            return Destination(seeds.SeedFinalizeView)
        except DiscardPending:
            return Destination(seeds.SeedDiscardView)
        except Diagnostics:
            return self._lab()
        except DeviceControls:
            return self._device_controls()
        except (CancelTransaction, CancelGeneration):
            return Destination(MainMenuView)
        except TimeoutError as error:
            if error.args == ("Camera timed out",):
                return Destination(CameraConnectionErrorView,clear_history=True)
            raise
        except (ExitApp, StopIteration):
            raise
        except OSError:
            if issubclass(dest.View_cls,scans.ScanView) or self.camera is not None or self.confirming_backup:
                return Destination(CameraConnectionErrorView,clear_history=True)
            return Destination(ErrorView,dict(text="Device input or output failed."),clear_history=True)
        except InvalidSeedException:
            return Destination(ErrorView,dict(title="Invalid seed", text="Check the seed words and checksum.",
                                               button_text="Back to Home"),clear_history=True)
        except (ValueError, UnsupportedTransaction):
            return Destination(ErrorView, dict(title="Cannot continue",text="Invalid or unsupported data.",
                                                button_text="Back to Home"),clear_history=True)
        except Exception:
            # Never render an exception payload or write a traceback containing wallet data.
            return Destination(UnhandledExceptionView,dict(error=["Operation failed",
                                "The current action was stopped.","Return Home and try again."]),clear_history=True)
        finally:
            # Back history needs constructor arguments only.
            if hasattr(dest,"view"):
                del dest.view


def run_menu(app,display,keyboard):
    try:
        while True:
            host = MenuController(app,display,keyboard)
            before = deepcopy(app.settings)
            token = active.set(host)
            try:
                host.navigate()
            except ExitApp:
                return
            except TimeoutError:
                for key in (C.SETTING__SCRIPT_TYPES,C.SETTING__SIG_TYPES,C.SETTING__XPUB_QR_FORMAT):
                    if not host.app.settings.get_value(key):
                        host.set_value(key,before.get_value(key))
                app.reset()
                keyboard.pending.clear()
            finally:
                active.reset(token)
                host.clear_back_stack()
                if host.camera is not None:
                    host.camera.stop_video_stream_mode()
    finally:
        app.reset()
