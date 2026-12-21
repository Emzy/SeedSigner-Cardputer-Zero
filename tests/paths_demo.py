"""Public SeedSigner Electrum example and custom account export."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from PIL import Image
import zxingcpp
from probe.app import render
from probe.optics import qr
from test_paths import load, PUBLIC, PROFILE
from test_wallet import example, flow, decoded

out = Path("build")
out.mkdir(exist_ok=True)
h,entry = load()
assert h.app.pending_fp == "4d09c771"
final = render(h.app)
h.app.handle("4")
address = flow(h.app,"6",["4","4","back","back","back"])
assert decoded(address) == ["bcrt1qptq9u3l5mmwqg0lan4vq4yxlj6pewdgvs9aktc"]
app = example()
app.network = "R"
app.settings.set_value("script_types",["nat","nes","leg","tr","cus"])
export = flow(app,"7",["4","f","ok",*"84h 1h 7h","ok","5","ok","ok","back"])
assert decoded(export)[0].startswith("[73c5da0a/84'/1'/7']vpub")
sheet = Image.new("RGB",(652,532),"#333333")
for n,frame in enumerate([entry[0],final,address[2],export[12],export[-2],export[-1]]):
    sheet.paste(frame,(4+324*(n%2),4+176*(n//2)))
sheet.save(out/"paths.png")
image = qr(PROFILE,720)
assert zxingcpp.read_barcode(image).bytes == PROFILE.encode()
buf = BytesIO()
image.save(buf,"PNG")
(out/"paths.html").write_text(f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CardputerZero · Electrum and custom paths</title>
<style>body{{background:#17191b;color:white;max-width:42rem;margin:auto;padding:1rem;font:16px/1.5 system-ui}}
strong,h2{{color:#ffb444}}img{{display:block;margin:auto;width:min(90%,47vh);image-rendering:pixelated}}
code{{overflow-wrap:anywhere}}ol{{columns:2}}</style>
<h1>Electrum and custom paths</h1><strong>Public Regtest examples only. Never fund these wallets.</strong>
<h2>1 · SettingsQR</h2><p>Home → Scan. Review every setting before applying. This profile enables Electrum and custom paths. Omitted options reset to SeedSigner defaults.</p>
<img alt="Electrum Lab SettingsQR" src="data:image/png;base64,{b64encode(buf.getvalue()).decode()}">
<code>{PROFILE}</code>
<h2>2 · Electrum</h2><p>Seeds → Load a Seed → Enter Electrum seed. Press 7 to choose Electrum. Type each word and press Enter.</p>
<ol>{''.join('<li>'+word+'</li>' for word in PUBLIC.split())}</ol>
<p>Check <strong>4d09c771</strong>. Choose Done without an extension. In Address explorer check Receive #0.</p>
<code>{decoded(address)[0]}</code>
<h2>3 · Custom xpub</h2><p>Load the separate BIP39 public 12-word zero-entropy example. Select Export xpub → Single Sig → Custom Derivation. After m/ type <code>84h 1h 7h</code> (Sym + N, Space or S inserts a slash), press Enter, choose Static and check the exported key.</p>
<code>{decoded(export)[0]}</code>""")
