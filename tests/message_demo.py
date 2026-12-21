"""Public zero-entropy parent seed and Regtest demonstration. No network access."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from PIL import Image
import zxingcpp
from test_message import sign_demo, public_seed, child, REQUEST, session
from probe.app import render
from probe.optics import qr


def sender():
    code = qr(REQUEST,540)
    assert zxingcpp.read_barcode(code).text == REQUEST
    buf = BytesIO()
    code.save(buf,"PNG")
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SeedSigner Lab · Sign message</title>
<style>
body{max-width:660px;margin:auto;padding:16px;background:#151515;color:#efefef;font:16px/1.5 system-ui;text-align:center}
b{color:#ffa319}img{display:block;margin:12px auto;width:min(85vw,48vh,540px);image-rendering:pixelated}
p,h2{margin:.6em 0}code{overflow-wrap:anywhere}
</style>
<h2>SeedSigner Lab · <b>Regtest</b></h2>
<p>Public example only. Never fund this wallet.</p>
<p>Select Regtest in Settings. From Home press 5 → 8 → 4 → 4 for the public 12-word seed. In Seed options choose Sign message on the second page.</p>
<img alt="Public Regtest signmessage request" src="data:image/png;base64,IMAGE">
<p><code>REQUEST</code></p>
<p>Check <b>73c5da0a</b> and the address<br><code>ADDRESS</code></p>
<p>Q cancels. S signs after review. The device returns a Base64 signature QR.</p>
</html>"""
    from seedsigner.helpers.embit_utils import get_single_sig_address
    address = get_single_sig_address(public_seed().get_xpub("m/84h/1h/0h"),embit_network="regtest")
    Path("build/message.html").write_text(html.replace("REQUEST",REQUEST).replace("ADDRESS",address).replace("IMAGE",b64encode(buf.getvalue()).decode()))


if __name__ == "__main__":
    sender()
    host,_ = session([],seed=public_seed())
    host.app.handle("f")
    _,children = child()
    signature,images = sign_demo()
    Path("build/public-message.sig").write_text(signature+"\n")
    frames = [render(host.app),children[0],children[2],children[3],children[4],children[-1],*images[-4:]]
    sheet = Image.new("RGB",(664,898),"#383838")
    for i, frame in enumerate(frames):
        sheet.paste(frame,(8+328*(i%2),8+178*(i//2)))
    sheet.save("build/message.png")
