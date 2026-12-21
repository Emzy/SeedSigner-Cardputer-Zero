# SeedSigner Lab for CardputerZero (made with AI)

**Experimental 0.14.0 • Public test phrases only. Never enter, scan or fund a real wallet.** This unofficial port accepts English 12- and 24-word BIP39 phrases and 12-word native SegWit Electrum seeds. It cannot tell a public example from a private wallet. Gh0st OS is networked, other software can observe the device, and Python cannot guarantee secure memory erasure. The app keeps seed state in process memory, disables core dumps in its launcher script and has no seed-save feature.

![Home](docs/home.png) ![Load a Seed](docs/load.png)

## Install

Follow the [host build instructions](#rebuild-and-test-on-the-host) to create the ARM64 package. Copy `build/seedsigner-cardputer_0.14.0_arm64.deb` to the full CardputerZero and run the following in its download directory. This installs or upgrades a separate **SeedSigner Lab** entry alongside any existing **SeedSigner QR Test**.

```sh
sudo apt-get install --no-install-recommends ./seedsigner-cardputer_0.14.0_arm64.deb
```

On Gh0st OS, press **S** on Home and search for SeedSigner Lab. Grant camera access for scanning and camera seed generation. Use **Z** for left, **X** for down, **C** for right and **F** for up in menus. These keys still type letters during word entry. Use **Tab** or arrows to move, **Enter** to choose, **Esc** to go back and **4–7** for the visible shortcuts. Exit from Home. With loaded seeds, the app asks for confirmation first.

## Menu and navigation in 0.14.0

[Device-rendered examples](docs/arm64/menu.png) show the original view order on the 320 × 170 display. **Home → 8** offers app restart and exit to the launcher. Both clear session data. Neither changes device power. **Esc** at Home asks for confirmation if seeds are loaded.

| Screen | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- |
| Home | Scan | Seeds | Tools | Settings | App controls |
| Load a Seed | Scan a SeedQR | 12 words | 24 words | Create a seed, or Electrum if enabled | Public examples |
| Seed options | Scan transaction | Export xpub | Address explorer | Backup seed | — |
| Tools | Camera | Dice | Final word | Address explorer | Lab tools |

These are first-page shortcuts. Press **F** from the first row to wrap to the last row, or **X** to move down. With Electrum enabled, Create a seed moves to the second page. Tools also contains Verify address. The lab menu retains the display and QR diagnostics.

The launcher calls the original Home, Tools, seed management and error views. [The sync script](scripts/sync_wallet.py) copies those classes and the navigation sections from [SeedSigner 0.8.8](https://github.com/SeedSigner/seedsigner/tree/5f7bffd48e2ebbd279216b7e5977a5dee572c972/src/seedsigner). [The launcher adapter](probe/navigation.py) handles the session, LCD, app controls and sanitized failures. Network mismatch and disabled-option screens offer a direct route to Settings. After changing a setting, scan the request again. The older shortcut harness remains for focused tests. [Menu tests](tests/test_menu.py) exercise the active launcher loop.

## Try a public example

1. From a fresh Home press **5 → 8 → 4** for Seeds, Public examples, 12 words. Verify **73c5da0a**. The 24-word example ends with **5** instead and shows **5436d724**.
2. At Finalize press **4** for Done. Use **7 → 4** for Backup seed and word review. Press Enter to advance through four words at a time.
3. **Esc** at Seed options returns Home. Open Seeds to select another seed or load one. To discard a loaded seed, choose **Discard seed** at the bottom of its options and confirm the fingerprint.
4. In Settings, press **8** for device controls to change the auto-clear interval or clear every seed. The default is 120 seconds of inactivity in the menu and seed flow. Each camera or display tool has a fixed limit of the selected duration. The timeout runs while the app is scheduled. Exit the app before switching tasks.

## Electrum and custom xpub paths

Both options start disabled. In **Settings → Advanced**, enable **Electrum seeds** and select **Custom Derivation** under **Script types**. Keep the standard scripts checked for address exploration. Alternatively scan the [public Regtest SettingsQR and examples](docs/paths.html) from Home. Check all changes before applying the profile. See the [device preview](docs/arm64/paths.png).

### Electrum

From **Seeds → Load a Seed**, press **7** for **Enter Electrum seed**. Read the warning, enter each word and press Enter to accept the highlighted match. Tab cycles matches. **Use Electrum entry explicitly.** The Home scanner treats mnemonic QRs as BIP39. A phrase valid in both formats leads to different wallets.

- SeedSigner 0.8.8 accepts 12-word native SegWit Electrum seeds. On Finalize, **5** opens **Custom Extension** when passphrases are enabled. The Electrum model lowercases the extension and normalizes whitespace. Check the reviewed extension and fingerprint.
- The upstream public phrase on the test page gives **4d09c771** without an extension. On Regtest its first receive address is `bcrt1qptq9u3l5mmwqg0lan4vq4yxlj6pewdgvs9aktc`.
- Electrum overrides the script and account path. Single sig uses `m/0h` and multisig uses `m/1h`. Backup offers words only. Electrum seeds do not support SeedQR export or BIP85 child seeds.
- Entry is also available when choosing a signer or loading a seed during address exploration or verification.

### Custom derivation

Load a **BIP39** public example, then choose **Seed options → Export xpub → Single Sig or Multisig → Custom Derivation**. The editor supplies `m/`. Press **Sym + N**, **Space** or **S** for a slash and **H** for an apostrophe. Literal slash and apostrophe also work. Use Backspace to correct, Esc to cancel and Enter to save. Each level must be 0 through 2147483647, without leading zeroes, optionally hardened. Paths must fit five LCD lines. Review the key origin and complete public key before exporting.

For the public zero-entropy 12-word example on Regtest, type `84h 1h 7h` (spaces insert slashes) and choose Static. Check for `[73c5da0a/84'/1'/7']vpub`. This is a per-export choice. SeedSigner 0.8.8 explicitly leaves custom address exploration unimplemented and rejects custom message-signing paths.

The sync script copies the pinned [seed model](https://github.com/SeedSigner/seedsigner/blob/5f7bffd48e2ebbd279216b7e5977a5dee572c972/src/seedsigner/models/seed.py), storage and [Electrum and derivation views](https://github.com/SeedSigner/seedsigner/blob/5f7bffd48e2ebbd279216b7e5977a5dee572c972/src/seedsigner/views/seed_views.py). CardputerZero supplies display, input validation with embit and controller integration. [Integration tests](tests/test_paths.py) also use the original Electrum PSBT fixture. Regenerate the offline examples with `PYTHONPATH=.:tests .venv/bin/python tests/paths_demo.py`.

## Universal QR scanner

Choose **Home → Scan (4)**. Point the camera at a single QR or hold an animated sequence steady until scanning completes. Press **Esc** to cancel. No format selection is needed. Use only public examples.

| Detected content | Next step |
| --- | --- |
| Numeric SeedQR, 12 or 24 English BIP39 words, or four-letter abbreviations | Check the seed fingerprint and choose whether to finalize. |
| CompactSeedQR | Choose **5** to review, then verify the fingerprint. Any unrelated 16- or 32-byte payload can resemble a compact seed. The default is Cancel. |
| Bitcoin address or supported bitcoin: URI | Verify against a seed or multisig descriptor. URI payment amounts are ignored. |
| Supported multisig wallet descriptor | Inspect the policy and cosigner fingerprints. |
| Static or animated PSBT | Select a signer and review the transaction. |
| signmessage request | Select a seed and review the message if enabled. |
| SettingsQR | Review changes and confirm before applying. |

Open the [offline scanner examples](docs/scan.html) on another display. Scan SettingsQR to select Regtest, then SeedQR and finalize the public seed **73c5da0a**. From Home scan **Address**, select this seed and check **Receive #6**. The descriptor example should show **2 of 3**. The animated PSBT has its own test signer. Cancel at signer selection. The **Unknown** example should return to Home after acknowledgement.

Dedicated scans retain their own restrictions. Use **Seeds → Scan a SeedQR** if a known compact seed has bytes that also match a text format. Unsupported QR types, including standalone xpub imports, have no import destination.

The [sync script](scripts/sync_wallet.py) copies the complete upstream [scan_views.py](https://github.com/SeedSigner/seedsigner/blob/5f7bffd48e2ebbd279216b7e5977a5dee572c972/src/seedsigner/views/scan_views.py) unchanged. The copied [DecodeQR](seedsigner/models/decode_qr.py) handles type detection and fragment assembly. CardputerZero provides capture via ZXing, LCD and keyboard handling, checks for ambiguous or malformed payloads and navigation into existing wallet flows. See [device-rendered screens](docs/arm64/scan.png). Regenerate the examples with `PYTHONPATH=.:tests .venv/bin/python tests/scan_demo.py`.

## Settings and SettingsQR

Open **Settings** with **7**. Press **7** again for **Advanced**. Use **X/F** to move down/up, **Enter** to select or toggle, and **Esc** to finish a selection or go back. Keys **4–7** select visible rows. Press **8** at the top level for the CardputerZero controls. Exit the app to reset settings. Clearing seeds alone keeps settings in memory.

- General settings include denomination display. The transaction arithmetic page always gives exact sats.
- Advanced includes network, QR density, signature and script choices, xpub formats and details, passphrase mode, camera rotation, Compact SeedQR, BIP85, message signing and warnings. Passphrase requirements apply when finalizing new seeds. Existing seeds are unchanged.
- Only English is available. Persistent storage, microSD notifications, partner logos, brightness tips, display drivers and LCD inversion are unavailable. Hardware entries explain the fixed display. I/O test shows keyboard events on the LCD.
- Startup keeps the port's sats display, enabled BIP85 and message signing, and expanded script and xpub choices. **SettingsQR replaces omitted visible options with upstream defaults**, which can disable BIP85 and message signing. Review all changes including warnings and network. Alternate display drivers prevent import.

Open the [public SettingsQR](docs/settings.html) on another display. Choose **Home → Scan**. From startup defaults expect **Cardputer Test**, **Regtest** and **High** density. Press **Enter** through review and **5** to apply, or **Esc** to cancel. Press **Enter** to return home. Check the [LCD preview](docs/settings.png).

The [sync script](scripts/sync_wallet.py) copies the original [settings model](https://github.com/SeedSigner/seedsigner/blob/5f7bffd48e2ebbd279216b7e5977a5dee572c972/src/seedsigner/models/settings.py), definitions and [views](https://github.com/SeedSigner/seedsigner/blob/5f7bffd48e2ebbd279216b7e5977a5dee572c972/src/seedsigner/views/settings_views.py) with screen imports redirected. The port provides [session storage and preflight](probe/settings.py) and [LCD adapters](seedsigner/gui/screens/settings_screens.py). Regenerate the offline example with `PYTHONPATH=.:tests .venv/bin/python tests/settings_demo.py`.

## BIP85 child seeds

From the first row in Seed options, choose **BIP-85 child seed** on the second page. Choose 12 or 24 words, type a decimal index from 0 to 2147483647, and press Enter. Backspace edits the index. An empty field selects index zero. Check the parent fingerprint before proceeding. A parent with a different passphrase derives different children.

After the privacy warning, review the child words and use the optional backup quiz. The copied flow returns to the parent seed. It does not add the child to In-Memory Seeds. With the public 12-word zero-entropy parent, no passphrase, 12 child words and index zero, the child starts with `prosper short ramp` and ends with `fold`. Never fund this example.

## Sign a Bitcoin message

Open [the public message target](docs/message.html) on another screen and select Regtest on the device. Load the public 12-word example. In Seed options choose **Sign message** on the second page. Alternatively, **Home → Scan** accepts the request first and then lets you select or load a seed. Use only public test data. These are real signatures.

The test QR contains the following request.

```text
signmessage m/84h/1h/0h/0/0 ascii:SeedSigner Lab public test
```

1. Check every page of the message. Display quotes and JSON escapes make whitespace and control characters visible. They are separate from the signed bytes. Enter advances, Esc returns and Q cancels.
2. Check signer `73c5da0a`, path `m/84'/1'/0'/0/0` and address `bcrt1q6rz28mcfaxtmd6v789l9rrlrusdprr9pz3cppk`. Only a fresh **S** on this screen approves signing.
3. Scan the Base64 signature QR with a compatible verifier. Esc returns Home. This is SeedSigner's recoverable Bitcoin Signed Message format. BIP322 is outside this build.

The camera adapter rejects empty requests and messages the upstream decoder would truncate at a repeated `ascii:` marker. A network mismatch stops signing. Set the intended network manually and rescan.

[CardputerZero screens using the public example](docs/arm64/message.png)

The ARM64 test fed simulated camera frames through the scanner and decoded the returned signature QR. The Mac verified that signature with OpenSSL and checked that the recovered public key matched the requested path. Physical camera capture is still untested for this flow.

The seven BIP85 and sign-message [view classes](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/views/seed_views.py), [child derivation method](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/models/seed.py), [request decoder](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/models/decode_qr.py) and [signing helper](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/helpers/embit_utils.py) are copied from SeedSigner 0.8.8. The device adapters handle scan routing, keyboard input, display pagination and confirmation.

## Back up and verify a SeedQR

**Both formats reveal the complete mnemonic.** A BIP39 passphrase is separate. A successful scan checks the words only. Use public test data on this networked device. The app displays the QR in memory and does not export a file.

1. Open [public scan targets](docs/seedqr.html) on another screen. Load one of the public examples above. In Seed options press **7** for Backup seed, then **5** for Export as SeedQR. **4** in Backup seed instead opens the word review and optional quiz.
2. Select **4** for Standard or **5** for Compact. Read the warning. Check the grid size and use the matching blank SeedSigner template below.
3. At the full QR press **Enter** to zoom. Move between labeled zones with **Z** left, **X** down, **C** right and **F** up. Copy the black modules inside the highlighted zone. On 29 × 29 paper, the last column and row of zones each have four modules along the outer dimension.
4. Press **Enter** to finish. Choose **Confirm SeedQR** and scan your paper copy. A match returns to Seed options after acknowledgement. A mismatch or unreadable QR returns to the grid. **Done** skips verification. **Esc** during scanning returns to the confirmation prompt. Inactivity clears the session, including during transcription.
5. For a test without paper, scan the public target matching your example. Switch word count to test rejection. A different format encoding the same mnemonic will still match.

| Words | Standard SeedQR | CompactSeedQR |
| --- | --- | --- |
| 12 | 48 digits · [25 × 25](templates/grid_25x25.pdf) | 16 bytes · [21 × 21](templates/grid_21x21.pdf) |
| 24 | 96 digits · [29 × 29](templates/grid_29x29.pdf) | 32 bytes · [25 × 25](templates/grid_25x25.pdf) |

[LCD preview with public examples](docs/arm64/seedqr.png)

The staged ARM64 tests compared every zoomed module with the whole QR in all four cases, decoded the rendered symbols, and exercised confirmation, rejection, retry, cancellation and timeout. These tests used simulated camera frames. A physical paper-to-camera scan remains unverified.

The sync script copies the [backup and confirmation views](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/views/seed_views.py), [zoom screen](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/gui/screens/seed_screens.py), [QR tests](https://github.com/SeedSigner/seedsigner/blob/0.8.8/tests/test_seedqr.py) and blank grid PDFs from SeedSigner 0.8.8. The port displays the original square zoom screen at 160 × 160 pixels and redraws each zone without animation. It uses SeedSigner's encoders, QR helper and seed decoder. Seed-only scans route 16 or 32 raw bytes directly to CompactSeedQR decoding. Arbitrary binary QR data of those lengths can also decode as a mnemonic. Always check the example fingerprint after import.

## Generate a test seed or calculate the final word

From Home press **6** to open **Tools**. Never use these seeds for funds. Keep the camera pointed at a non-sensitive test scene.

| Key | Tool | Controls |
| --- | --- | --- |
| 4 | New seed from camera | Wait for 50 distinct, non-flat preview frames. Press Enter to capture a separate image. Use Z or Esc to reshoot, C or Enter to accept. Choose 12 or 24 words. |
| 5 | New seed from dice | Select 12 words for 50 rolls or 24 words for 99 rolls. Type 1–6. Backspace undoes an entry. Esc returns to length selection. |
| 6 | Calculate 12th / 24th word | Enter the first 11 or 23 words using prefixes and Enter. Then supply 7 or 3 coin flips (heads 1, tails 0), select a BIP39 word, or choose zeros. Inspect the checksum and resulting word, then load or discard. |

Camera and dice flows show the privacy warning, four words per page and an optional backup quiz. Use Enter to advance. Choose Verify to check the words or Skip to enter Finalize. Done adds the seed to the in-memory list. Esc at Finalize opens a discard confirmation.

For a reproducible 12-word dice test enter `123456` eight times followed by `12`. SeedSigner's public test vector begins with `unveil nice picture` and ends with `tourist`. For a final-word test enter `abandon` eleven times and choose **Finalize with zeros**. Expect `about` and fingerprint `73c5da0a`. With 23 copies of `abandon`, expect `art`. These examples are public and predictable.

[Seed tool screens using synthetic input](docs/arm64/generation.png)

The [mnemonic helper](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/helpers/mnemonic_generation.py), [generation and checksum views](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/views/tools_views.py), [camera preview and review screens](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/gui/screens/tools_screens.py), word entry, privacy warning and backup quiz are copied from SeedSigner 0.8.8. The device adapters connect them to evdev, the LCD and rpicam-vid. The port reads 320 × 320 preview frames and a 640 × 640 final frame from separate YUV420 streams in memory, converts them to RGB and rotates them 180 degrees. No camera images or roll logs are written by the app. The preview checks detect blank and repeated frames. They do not measure entropy quality. Camera testing used synthetic streams and did not verify physical sensor behavior.

## Other input methods

- **Enter 12-word seed** or **Enter 24-word seed** accepts lowercase English words. Type a prefix, check the highlighted suggestion, then press Enter or Space. Tab cycles through matches. Backspace on an empty field returns to the previous word. Esc goes back one word or cancels at the first word. Checksum failures allow correction or restart.
- **Seeds → Scan a SeedQR** reads numeric SeedQR and binary CompactSeedQR. Use these public zero-entropy targets on another screen, [12 words](docs/public-seedqr-12.png) or [24 words](docs/public-seedqr-24.png). Always check the displayed fingerprint.
- **Home → Scan** automatically detects the supported QR formats listed above. **Tools → 8 → QR loopback** keeps the earlier [public QR transport test](docs/targets.html). Tools includes animated playback, a static QR and LCD calibration. Press **8** to pause or resume animation.

## Passphrases, address explorer and xpub export

[Current menu preview](docs/arm64/menu.png)

- **Passphrase** — At Finalize press **5** before choosing Done. Use Shift for capitals and Tab for the symbol picker. Entry accepts printable ASCII via the CardputerZero keyboard. A centered dot represents a space, including leading and trailing spaces. Both entry and review show the text on screen. Enter reviews the phrase, then advances through review pages and accepts on the last page. Esc on review edits it. Esc on entry opens the upstream discard or skip dialog. The 12-word public example with uppercase `TREZOR` changes the fingerprint from `73c5da0a` to `b4e3f5ed`. Each passphrase selects a different wallet. Backup words do not include the passphrase.
- **Address explorer** — In Seed options press **6**. Choose Native Segwit, Nested Segwit, Legacy or Taproot, then Receive or Change. Move through the ten-address list with Z/X/C/F. Select an entry to see the full address and QR. Esc returns to the list. Select the last item for the next ten. This build explores standard single-signature account 0 paths.
- **Export xpub** — In Seed options press **5**. Choose Single Sig or Multisig, the script type and Animated (UR crypto-account), Static or Specter legacy. Check the privacy warning, fingerprint, derivation and full key before pressing Enter to display the QR. Press **8** to pause or resume animation. Leaving the export QR returns Home. Static and Specter exports include the key origin and the upstream version prefix, which can be zpub, ypub or another network/script-specific prefix. Share public test account data only.
- **Network** — Home → Settings → Advanced → Bitcoin network offers Mainnet, Testnet and Regtest. The choice lasts until process exit. The network label selects offline derivation and encoding. The app does not fetch transactions or balances.

## Explore and verify addresses

Use the [offline address test page](docs/addresses.html) on another screen. Choose **Regtest** in Settings for these public examples. From Home choose **Tools**.

- **7 · Address explorer** offers the original source selector. Choose **Scan wallet descriptor**, scan the descriptor, check the 2-of-3 policy and fingerprints, then press Enter. Choose Receive or Change. Select an index to see the full address and QR. The last row advances ten addresses. Esc restores the list selection. In-memory seeds, SeedQR and manual test words are also available.
- **F → Enter · Verify address** expects the address QR first, then the descriptor. For P2SH choose Multisig when prompted. For single-signature addresses select or load a seed. Verification follows the network detected from the scanned address. SeedSigner labels shared testnet/regtest Base58 addresses as Testnet. Check the entire address, branch and index on the success screen.
- **8 → F → Enter · Scan multisig descriptor** inspects the policy and fingerprints without opening the explorer.

Try Receive #5, Change #4 and Receive #14. The upstream worker searches both branches from index zero. **4** skips ten indices during the search, which can miss a match. **5** or **Esc** cancels. A timeout ends the session and clears in-memory seeds. Stopping without a match does not establish that the address belongs to another wallet.

[Address explorer and verification screen preview](docs/arm64/addresses.png)

The generator copies SeedSigner 0.8.8's address source selection, explorer, scanner, seed selection, verification and success view classes verbatim, including the address search worker. It also copies [threads.py](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/models/threads.py). The port supplies the screen layout, menu shortcuts, input polling, session settings and routes back to the existing seed-entry UI.

## Scan, review and sign a PSBT

**This test build produces real signatures and accepts external PSBTs.** The LAB label does not enforce a network or restrict signing to public examples. Never use private wallet data or funds. The app does not broadcast transactions.

1. Open [the offline signing test](docs/signing.html) on a second screen. It contains a public SeedSigner regtest transaction and matching SeedQR. This is a different wallet from the zero-entropy examples above.
2. From Home press **7 → 7 → 4 → 6** to select Regtest. Return Home and press **4** to scan the animated transaction. From Seed options, **4** scans with that seed preselected if its fingerprint matches.
3. At Select Signer, choose **Scan a seed** and display **Test SeedQR** on the second screen. Choose Done with no passphrase. For this fixture the fingerprint is `394aed14`. You can also select an in-memory seed or enter test words.
4. Check the amounts, warnings, complete destination addresses and all return paths. **Enter** advances one page. **Esc** goes back. **Q** cancels review. For the public fixture expect 2 inputs totaling 2,046,767,903 sats, 123,456 sats to `bcrt1q7cw0wzy8g6mq5qvkpvhnk5gsps5ncy3srp0n2j`, 2,046,644,175 sats across 3 change outputs and a fee of 272 sats.
5. The final screen discards buffered keyboard input. Only a fresh **S** press approves signing. **Q** cancels. The signed result is an animated UR crypto-psbt. **8** pauses or resumes. **Esc** returns Home. As in SeedSigner, the signed PSBT is trimmed for return to the originating coordinator, which retains the original transaction metadata.

![Regtest transaction review and signed QR](docs/psbt-review.png)

The port copies the [PSBT parser](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/models/psbt_parser.py), [review and signing views](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/views/psbt_views.py), [scanner views](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/views/scan_views.py) and [decoder](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/models/decode_qr.py). The sync script keeps the upstream bodies and adjusts imports. ZXing supplies camera bytes through the pyzbar interface. The device adapters handle layout, controls, navigation and error display. The decoder supports UR2, Base64, Base43, Specter and BBQr input. The public end-to-end test uses UR2.

The host suite passed 323 tests, including 199 upstream PSBT parser and QR decoder tests. The staged ARM64 build passed 87 unit tests on the CardputerZero plus the upstream BIP85 vector test. The device-generated signatures were verified on the Mac. The physical camera-to-LCD signing round trip remains untested. The signing test sends rotated public QR frames through the camera adapter, decodes the rendered result, compares the unsigned transaction bytes and checks the signatures. The separate verification script checks the two ECDSA signatures with OpenSSL using embit's transaction digests and combines them with the original metadata for local embit finalization. No node connection is required.

## Multisig descriptor and PSBT test

The sync script copies SeedSigner's ScanWalletDescriptorView and the load, unsupported, verify and display descriptor views from the [upstream seed views](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/views/seed_views.py). SeedSigner's PSBT parser checks the descriptor against inputs owned by this signer and every change or self-transfer output. It supports ranged sortedmulti descriptors with receive and change branches. A wrong input wallet allows retry via Esc. A mismatched change address ends the transaction.

1. Open [the offline multisig example](docs/multisig.html) on another screen. For standalone inspection, choose **Home → Scan** and scan **Descriptor**. This displays the policy and fingerprints and forgets the descriptor on exit.
2. Select **Regtest** in Settings. Scan **Transaction** from Home, then choose **Scan a seed** and display **SeedQR**. Choose Done without a passphrase. Expect signer `0fb882ff`, 1,000,000 sats sent, 98,999,000 sats change and 1,000 sats fee.
3. At Unverified Change press **Enter → Verify multisig change → Scan descriptor**. Display **Descriptor**. Confirm **2 of 3** and fingerprints `0fb882ff`, `03cd0a2b`, `0f889044`. Return to the transaction and check **Verified** and the full change address. The descriptor stays in memory only for this review.
4. SeedSigner also offers **Skip verification**. When the PSBT lacks enough cosigner information this leads to a warning with a Proceed anyway option. For this test use the verified route. Press **S** on the final screen to produce a partial signature. Return the animated QR to the original coordinator. One signature alone cannot complete this example.

[CardputerZero review screens for the second cosigner](docs/arm64/multisig.png)

The staged package signed the same public fixture separately with two cosigners using simulated camera input. The Mac verified both returned signatures with OpenSSL using embit digests, checked the unsigned transaction bytes and combined the signatures for local finalization. Nothing was broadcast.

## Upstream source verification

The passphrase, explorer and xpub features use the [SeedSigner 0.8.8 seed views](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/views/seed_views.py), [address explorer views](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/views/tools_views.py), [QR encoders](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/models/encode_qr.py) and [embit helpers](https://github.com/SeedSigner/seedsigner/blob/0.8.8/src/seedsigner/helpers/embit_utils.py). The feature view class bodies are copied verbatim. The generator supplies imports and return points for the port. It redirects the encoder imports to the existing UR2 and settings modules. The CardputerZero controller, screen adapters, input handling and menu integration live in `seedsigner/controller.py`, `probe/wallet_ui.py`, `probe/device.py` and `probe/app.py`.

The [urtypes source](https://github.com/selfcustody/urtypes/tree/7fb280eab3b3563dfc57d2733b0bf5cbc0a96a6a) matched the SHA-256 in SeedSigner's pinned requirements, `bab06f952d9c93c8756068e2252751840b3c7ba102cdb273c4325c57e991bd2e`. See [license](urtypes/LICENSE). With a SeedSigner checkout containing commit `5f7bffd48e2ebbd279216b7e5977a5dee572c972`, run the following to verify the generated files. Omitting `--check` replaces those files with fresh copies.

```sh
.venv/bin/python scripts/sync_wallet.py /path/to/seedsigner --check
```

The staged 0.4.0 build passed 29 device tests using public inputs, including decoding the rendered QR frames and checking known receive and change addresses. All 46 host tests passed, including 16 upstream tests. Physical keyboard passphrase entry and optical reads of these new QR screens remain to be verified.

## Implementation and verification

The Pillow UI in [probe/app.py](probe/app.py) follows upstream Home and seed navigation on a 320 × 170 panel. It uses SeedSigner [0.8.8 seed models](https://github.com/SeedSigner/seedsigner/tree/0.8.8/src/seedsigner/models), the original icon font and the upstream seed storage class. The seed module imports constants directly from settings_definition to avoid booting Raspberry Pi settings services. Vendored [embit 0.8.0](https://pypi.org/project/embit/0.8.0/) includes the upstream ARM64 native library and Python fallback. The source archive matched SeedSigner’s requirements hash `8bf4b10073c67400370ce523fb16f035fe759f6fdd987c579bdcc268d75ed770`. See [embit license](embit/LICENSE).

All 20 host tests passed. On Debian 13 ARM64, 19 tests passed against both the staged and installed 0.3.0 builds. The installed files matched the staged package, and both launcher entries are present. The device loaded the native backend. Tests include public BIP39 vectors, numeric QR image decoding, invalid checksums, duplicates, cancellation, discard, timeout, simulated input and QR playback. The physical launcher and example fingerprint test passed. Version 0.3.1 rotates both camera previews by 180 degrees while preserving the original decoder input.

## Rebuild and test on the host

Tested with Python 3.14 on macOS. Run from this directory.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-host.txt
.venv/bin/python make_demo.py
.venv/bin/python -m pytest -q tests
PYTHONPATH=. .venv/bin/python tests/wallet_preview.py
PYTHONPATH=. .venv/bin/python tests/signing_demo.py
PYTHONPATH=. .venv/bin/python tests/verify_signed.py build/public-signed.psbt
PYTHONPATH=. .venv/bin/python tests/multisig_demo.py
PYTHONPATH=. .venv/bin/python tests/verify_multisig.py build
PYTHONPATH=. .venv/bin/python tests/address_demo.py
PYTHONPATH=. .venv/bin/python tests/generation_demo.py
PYTHONPATH=. .venv/bin/python tests/backup_demo.py
PYTHONPATH=. .venv/bin/python tests/message_demo.py
PYTHONPATH=. .venv/bin/python tests/verify_message.py build/public-message.sig
```

The build writes the Debian package and offline sender page to `build/`. The checked-in [animated output preview](docs/echo.gif) and other examples live in `docs/`. For HTML examples, download or clone the repository and open the files locally so their scripts can run. Tests use ZXing to read the rendered QR images and SeedSigner UR2 to reconstruct the payload. Physical capture uses rpicam-vid and ZXing, with a 640 × 480 YUV420 stream.

## Source and scope

The port is distributed under the [MIT license](LICENSE). Vendored components retain their own license notices.

The unmodified [UR2 helper directory](https://github.com/SeedSigner/seedsigner/tree/0.8.8/src/seedsigner/helpers/ur2) and the [public test vector](https://github.com/SeedSigner/seedsigner/blob/0.8.8/tests/test_decodepsbtqr.py#L75) come from SeedSigner 0.8.8 at commit `5f7bffd48e2ebbd279216b7e5977a5dee572c972`. See [SeedSigner license](probe/SeedSigner-LICENSE.md) and [UR2 license](probe/ur2/LICENSE). The [porting plan](PORTING_PLAN.md) describes the remaining application work.

## Earlier QR prototype 0.2.1

This version fixes missing parent directories in the Debian archive. Use 0.2.1 or later for installation. On Gh0st OS 0.7.1, dpkg confirmed installation of the app and both ZXing packages. All installed files matched the verified archive, and all nine device tests passed against the installed Python modules. The tenth host test checks the Debian archive structure.

The physical launcher test passed. Gh0st launched the app with the LCD and a virtual keyboard. The menu, animated playback (5), pause and resume (8), and return to home (Esc twice) worked. After exit, the process and virtual keyboard were gone and the shell remained active.

## Device validation for 0.2.0

Nine tests passed on macOS and the extracted Debian build on Gh0st OS 0.7.1. The input tests simulate key presses, repeats and releases. On the device, [panel_check.py](tests/panel_check.py) wrote the color bars, menu and eight animated frames to the LCD framebuffer, compared all ten frames byte-for-byte, decoded the eight QR codes from readback and restored the previous pixels. This check is separate from optical verification with a second camera.

## Device validation for 0.1.1

The extracted package passed all seven tests on a CardputerZero running Debian 13 ARM64 with Python 3.13 and Debian ZXing 2.3.0. The framebuffer reported RGB565 with a 640-byte stride. The built-in TCA8418 keyboard advertises both required keys. Camera enumeration found an IMX219. APT simulation resolved the two additional packages, libzxing3 and python3-zxing-cpp. These checks do not establish optical performance or launcher behavior.

For an optional 45-second live camera check, copy `tests/hardware_scan.py` to the device and run the following from the directory containing the script after installing the package. Display the animated target to the camera. This command verifies the rendered frames in memory without taking control of the LCD.

```sh
PYTHONPATH=/usr/lib/seedsigner-qr-test python3 -B hardware_scan.py
```

The live IMX219 test also passed on this device. The camera collected all five animated input fragments in 118 frames over 19.06 seconds, including startup and aiming. ZXing decoded all eight RGB565 output frames in memory and the reassembled payload matched the original public fixture. Reading the physical LCD with a second camera remains untested.
