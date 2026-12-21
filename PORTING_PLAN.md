# SeedSigner for CardputerZero

**Decision proposed** — Build an unofficial, standalone Python app launched by APPLaunch on the full CardputerZero. Ship the first prototype as a local ARM64 Debian package. Keep the upstream wallet logic, adapt the hardware and layout, and test with public fixtures only. The first milestone is a working optical round trip on the actual device.

## What we can reuse

The [M5Stack specifications](https://docs.m5stack.com/en/CardputerZero) list a Linux CM0 with 512 MB RAM, a 320 × 170 LCD, a 46-key keyboard and an IMX219 camera. The [community app list](https://github.com/CardputerZero) excludes Lite from camera support. Defer Lite until an external camera is separately validated.

Start from [SeedSigner 0.8.8](https://github.com/SeedSigner/seedsigner/releases/tag/0.8.8), commit `5f7bffd48e2ebbd279216b7e5977a5dee572c972`. Verify provenance and check for subsequent security fixes before building. Keep a small patch series against that pin, preserve MIT notices, and run upstream tests on every update. Keep platform modules, simulator, packaging and hardware acceptance tests in this repository. Avoid a second implementation of seed handling, QR protocols, transaction parsing or signing.

The [launcher](https://github.com/CardputerZero/launcher) supports external commands and desktop entries. Use the [Template](https://github.com/CardputerZero/Template) for packaging and input conventions and the [Camera app](https://github.com/CardputerZero/Camera) for libcamera and framebuffer behavior. The template's C++/LVGL UI would duplicate SeedSigner's Pillow screens. Validate the Python process first.

## Implementation sequence

### 1 · Prove the device path before porting screens

- Record the OS image and launcher versions, CPU architecture, Python ABI, package versions, available memory, device permissions and launcher exit behavior. Confirm the launcher releases the screen, built-in keyboard and camera. Check whether it captures previews or supports remote control.
- Install one disposable launcher entry. Render a color and geometry test through fbdev, checking stride, rotation, channel order and actual pixel format. Read key down, up and repeat events from the built-in evdev device. Open IMX219 through Picamera2 if supported by the image, otherwise use a small in-memory libcamera bridge. Never capture to files.
- Scan a public animated QR from a desktop wallet, reassemble it with upstream code, redisplay it and decode it independently. Test both static and animated payloads, different brightness levels and realistic camera distances. Measure time, dropped frames and peak memory. Exit and reopen ten times without stuck input or camera contention.
- **Pass condition** — Both directions work on hardware with the launcher restored after exit. If dense codes fail, reduce fragment size and tune frame timing before expanding scope. If the device requires broad privileges, resolve the permission model before handling any private data.

### 2 · Separate the platform from SeedSigner

Use one explicit startup profile for CardputerZero and one for the host simulator. Select backends before singleton initialization and Pi-only imports. Keep the original Pi path working. Paths below are relative to [src/seedsigner](https://github.com/SeedSigner/seedsigner/tree/0.8.8/src/seedsigner).

| Integration point | Change | Test |
| --- | --- | --- |
| `gui/renderer.py`, `hardware/displays/display_driver.py`, `models/settings_definition.py` | Add a fixed 320 × 170 canvas and Linux framebuffer driver. Disable Pi panel selection and SPI initialization on this profile. | Render identical Pillow frames to memory and the device. |
| `hardware/buttons.py` | Isolate the top-level GPIO import. Map navigation, center press and three action buttons to verified keys. Preserve polling, override, held-key and timeout behavior. | Replay key sequences. Require a fresh press for approval. |
| `hardware/camera.py`, `hardware/pivideostream.py` | Preserve frame formats, orientation and start/stop behavior. Bound the queue and release buffers on cancellation. | Replay recorded public QR frames, then repeat live. |
| `controller.py`, `hardware/microsd.py`, `models/settings.py` | Replace removable-boot-card assumptions with explicit app-mode behavior. Disable settings persistence, replace the card-removal prompt with an accurate warning, and make exit return to APPLaunch. | Verify startup without Pi services, timeout, cancellation, termination and clean relaunch. |

Use [upstream requirements](https://github.com/SeedSigner/seedsigner/blob/0.8.8/requirements.txt) as the dependency baseline. Check ARM64 compatibility for Pillow, embit, the native secp256k1 backend, pyzbar and libzbar. Separate OS camera bindings from Python package pins. Document any necessary version changes and rerun [upstream tests](https://github.com/SeedSigner/seedsigner/tree/0.8.8/tests) against the packaged runtime.

### 3 · Fit the review flow to 320 × 170

Start from the [320 × 240 layout](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/models/settings_definition.py). Reflow vertically, paginate long content and move hints beside square QRs. Render QR modules at integer scale with a clear quiet zone. Keep direct keyboard entry of secrets out of the prototype.

Build screenshot tests for the menu, scan progress, seed fingerprint, address, recipient count, each output, change, amounts, fees, warnings, approval and cancellation. Every address must be fully inspectable. Block approval if required review data cannot be presented. Test long addresses, large amounts, many outputs, held keys and back navigation on the physical LCD.

### 4 · Demonstrate one complete signing flow

Restrict the first build to a bundled public test mnemonic and known regtest fixtures, single-signature native SegWit (BIP84), one desktop coordinator and one animated PSBT format (UR2). Disable arbitrary seed import, generation, settings QR overrides and unsupported signing paths. A network label alone cannot enforce this scope.

1. Match the fingerprint, account public key and first receiving address against the coordinator.
2. Scan a partially signed Bitcoin transaction (PSBT), show recipients, verified change and fee, then require explicit approval.
3. Return the signed PSBT by QR. Independently validate the signature, compare the unsigned transaction and finalize in Bitcoin Core regtest. No public broadcast.
4. Exercise cancellation, corrupt QR fragments, wrong keys, unexpected change, excessive fees, unsupported scripts and camera failure. Require rejection or the expected upstream warning, with no silent signing. Confirm no signed QR after cancellation.

### 5 · Package and decide on wider use

Build an offline-installable ARM64 `.deb` with executable, icon, desktop entry, fonts, translations, license notices and dependency manifest. Test clean install, offline launch, upgrade and removal on a fresh image. Record build inputs, checksums and test results. Defer [AppBuilder store submission](https://github.com/CardputerZero/AppBuilder) and broader functionality until reviewed.

## Security boundary and release decision

[SeedSigner's security model](https://github.com/SeedSigner/seedsigner/tree/0.8.8#readme) relies on a dedicated offline device. CardputerZero has wireless networking, Ethernet, USB and writable system storage. A launcher app cannot establish trust in the OS or other processes. **Keep the stock-OS build for public test data only.** An app-level network check cannot establish an air gap.

Before considering real funds, separately evaluate a dedicated, verifiable offline image. Review radio and wired interfaces, USB roles, remote access, launcher automation, global input capture, display mirroring, privileged services, updates and boot integrity. Disable swap, core dumps, persistent logs and screenshots. Restrict device permissions and filesystem writes. Test normal exit, crashes and power loss with identifiable dummy data, then inspect storage and logs for remnants. Blank the display and release resources on exit. Python cannot guarantee erasure of every in-memory copy.

Require independent review of the OS, package, dependency chain and signing UI before lifting restrictions. If the platform cannot meet the intended threat model, keep the app experimental. Defer real seed import, passphrases, multisig, additional QR formats and camera entropy to separately reviewed milestones.
