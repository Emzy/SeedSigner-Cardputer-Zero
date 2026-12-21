"""Generate offline regtest targets and capture the public LCD test run."""
import json
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from PIL import Image
from test_signing import T, frames
from test_multisig import DESCRIPTOR, multisig_roundtrip, transaction
from seedsigner.models.encode_qr import SeedQrEncoder
from probe.optics import qr


def sender():
    def image(value):
        stream = BytesIO()
        qr(value, 660).save(stream, "PNG")
        return "data:image/png;base64," + b64encode(stream.getvalue()).decode()
    parts = frames(transaction().to_string())
    seed = SeedQrEncoder(mnemonic=T.seed.mnemonic_list).next_part()
    targets = [[image(part) for part in parts], [image(seed)], [image(DESCRIPTOR)]]
    Path("build/multisig.html").write_text("""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SeedSigner Lab · Multisig</title>
<style>
body{max-width:680px;margin:auto;padding:12px;background:#151515;color:#efefef;font:16px/1.45 system-ui;text-align:center}
b{color:#ffa319}button{border:none;border-radius:6px;padding:.6em;color:white;background:#383838;font:inherit;cursor:pointer}
button[aria-pressed=true]{color:black;background:#ffa319}
img{display:block;margin:12px auto;width:min(85vw,51vh,660px);image-rendering:pixelated}
p,h2{margin:.5em 0}
</style>
<h2>SeedSigner Lab · <b>2 of 3</b></h2>
<p>Public Regtest example only. Never fund this wallet.</p>
<button>1 · Transaction</button> <button>2 · SeedQR</button> <button>3 · Descriptor</button>
<img alt="Public test target"><div id="step"></div>
<p>Expect <b>1,000,000 sats</b> sent, <b>98,999,000 sats</b> change and a <b>1,000 sat</b> fee.</p>
<p>Check all three fingerprints<br><b>0fb882ff · 03cd0a2b · 0f889044</b></p>
<script>
const targets=TARGETS,buttons=document.querySelectorAll('button'),steps=[
'Select Regtest in Settings. From Home choose Scan.',
'Choose Scan a seed, then Done with no passphrase. Expect 0fb882ff.',
'Choose Verify multisig change and Scan descriptor. Confirm the policy and verified change before pressing S to add one signature.'];
let timer;
function show(n){
 clearInterval(timer);
 buttons.forEach((b,i)=>b.setAttribute('aria-pressed',i===n));
 let i=0;
 function draw(){
  document.querySelector('img').src=targets[n][i];
  document.querySelector('#step').textContent=steps[n];
  i=(i+1)%targets[n].length;
 }
 draw(); if(n===0)timer=setInterval(draw,450);
}
buttons.forEach((b,i)=>b.onclick=()=>show(i));show(0);
</script></html>""".replace("TARGETS",json.dumps(targets)))


if __name__ == "__main__":
    sender()
    for i, seed in enumerate(T.multisig_cosigner_seeds[:2]):
        signed, images = multisig_roundtrip(seed)
        Path(f"build/multi-{i}.psbt").write_bytes(signed.serialize())
    sheet = Image.new("RGB",(664,1076),"#383838")
    for i, frame in enumerate(images[-32:-20]):
        sheet.paste(frame,(8+328*(i%2),8+178*(i//2)))
    sheet.save("build/multisig.png")
