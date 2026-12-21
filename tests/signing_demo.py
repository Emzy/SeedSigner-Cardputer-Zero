"""Public SeedSigner fixture only. No user data or network requests."""
import json
from io import BytesIO
from pathlib import Path
from base64 import b64encode
from PIL import Image
from test_signing import T, frames, signed_roundtrip
from seedsigner.models.encode_qr import SeedQrEncoder
from probe.optics import qr


def sender():
    seed = SeedQrEncoder(mnemonic=T.two_input_seed.mnemonic_list).next_part()
    images = []
    for value in [seed, *frames()]:
        buf = BytesIO()
        qr(value, 570).save(buf, "PNG")
        images.append("data:image/png;base64," + b64encode(buf.getvalue()).decode())
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<title>SeedSigner Lab · Regtest</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{margin:0 auto;max-width:680px;background:#111;color:#efefef;font:16px/1.45 system-ui;text-align:center;padding:1em}
b{color:#ffa319}button{border:none;border-radius:6px;padding:.7em 1em;color:white;background:#383838;font:inherit;cursor:pointer}
button[aria-pressed=true]{color:black;background:#ffa319}
img{display:block;margin:16px auto;width:min(78vw,53vh,540px);image-rendering:pixelated}
p{margin:12px auto;max-width:570px}h2{margin:4px}
</style>
<h2>SeedSigner Lab · <b>Regtest</b></h2>
<p>Public example only. Never fund this wallet. In Settings choose Regtest, then use Home → Scan to scan the transaction first.</p>
<button id="tx" aria-pressed="true" onclick="show(true)">1 · Transaction</button>
<button id="seed" aria-pressed="false" onclick="show(false)">2 · Test SeedQR</button>
<img id="target" alt="Public test target"><div id="status"></div>
<p>At Select Signer, choose Scan a seed and switch to Test SeedQR. Choose Done without a passphrase. Expect <b>394aed14</b>, two inputs, one recipient of <b>123,456 sats</b>, three change outputs and a <b>272 sat</b> fee.</p>
<p>Recipient<br><code>bcrt1q7cw0wzy8g6mq5qvkpvhnk5gsps5ncy3srp0n2j</code></p>
<script>
const frames=TARGETS;
let timer;
function show(tx){
 clearInterval(timer);
 document.getElementById("tx").setAttribute("aria-pressed",tx);
 document.getElementById("seed").setAttribute("aria-pressed",!tx);
 let i=tx?1:0;
 function draw(){
  document.getElementById("target").src=frames[i];
  document.getElementById("status").textContent=tx?"PSBT · "+i+" / "+(frames.length-1):"Public 12-word SeedQR · 394aed14";
  i=i%(frames.length-1)+1;
 }
 draw(); if(tx)timer=setInterval(draw,450);
}
show(true);
</script></html>"""
    Path("build/signing.html").write_text(html.replace("TARGETS",json.dumps(images)))


def preview():
    psbt, images = signed_roundtrip()
    # The recorded test always ends with 21 QR frames followed by exit.
    sheet = Image.new("RGB",(664,720),"#383838")
    for i, frame in enumerate(images[-28:-20]):
        sheet.paste(frame,(8+328*(i%2),8+178*(i//2)))
    sheet.save("build/psbt-review.png")
    Path("build/public-signed.psbt").write_bytes(psbt.serialize())


if __name__ == "__main__":
    sender()
    preview()
