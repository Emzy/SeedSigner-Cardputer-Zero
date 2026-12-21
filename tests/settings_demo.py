"""Generate offline SettingsQR and LCD previews using public settings only."""
from pathlib import Path
from base64 import b64encode
from io import BytesIO
from PIL import Image
from probe.optics import qr
from test_settings import PROFILE, scan_profile
from test_signing import session

out = Path("build")
out.mkdir(exist_ok=True)
buf = BytesIO()
qr(PROFILE, 700).save(buf, "PNG")
(out/"settings.html").write_text(f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CardputerZero SettingsQR</title>
<style>body{{margin:2em auto;max-width:38em;font:17px system-ui;text-align:center;padding:0 1em}}
img{{width:min(90%,60vh);image-rendering:pixelated}}code{{overflow-wrap:anywhere}}</style>
<h1>Regtest · High QR density</h1>
<p>Open Scan on the home screen. Check every change before applying.
Omitted settings return to SeedSigner defaults. Use public test data only.</p>
<img alt="Cardputer Test SettingsQR" src="data:image/png;base64,{b64encode(buf.getvalue()).decode()}">
<p><code>{PROFILE}</code></p>""")
host, menu = session(["7","4","back","back","back"],None)
host.app.network = "M"
host.run(host.app.handle("7"))
host, frames = scan_profile(["ok","5","ok"])
assert host.app.network == "R" and host.get_value("qr_density") == "H"
sheet = Image.new("RGB",(652,534),"#323232")
for n,frame in enumerate(menu[:3]+frames[-3:]):
    sheet.paste(frame,(4+324*(n%2),4+176*(n//2)))
sheet.save(out/"settings.png")
