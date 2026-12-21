"""Public universal scanner examples, generated offline."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
import sys
from PIL import Image
import zxingcpp
from probe.app import render
from probe.optics import qr
from test_scan import home_scan, public_seed, payload, SINGLE, DESCRIPTOR, REQUEST, frames
from test_settings import PROFILE


def preview():
    seed = public_seed()
    h, scans = home_scan([payload(seed,True)],["5"])
    _, address = home_scan([SINGLE],["4","ok"],seed)
    _, descriptor = home_scan([DESCRIPTOR],["ok"])
    _, invalid = home_scan(["UNRELATED"],["ok"])
    sheet = Image.new("RGB",(652,532),"#333333")
    for n,image in enumerate([scans[0],scans[-1],render(h.app),address[-1],descriptor[-1],invalid[-1]]):
        sheet.paste(image,(4+324*(n%2),4+176*(n//2)))
    sheet.save("build/scan.png")


def page():
    seed = public_seed()
    words = seed.mnemonic_list
    samples = [
        ("SettingsQR",PROFILE,"Review Regtest and High QR density. Apply for the Regtest examples."),
        ("SeedQR",payload(seed,False),"Check fingerprint 73c5da0a. Choose Done for the address test."),
        ("CompactSeedQR",payload(seed,True),"Choose Review seed. Expect the same fingerprint."),
        ("Mnemonic"," ".join(words),"Expect the same 12-word seed."),
        ("Abbreviations"," ".join(w[:4] for w in words),"Expect the same 12-word seed."),
        ("Address",SINGLE,"Select seed 73c5da0a. Expect Receive #6."),
        ("Descriptor",DESCRIPTOR,"Check the 2-of-3 policy and fingerprints."),
        ("Message",REQUEST,"Expect a signer selection on Regtest. Esc cancels."),
        ("Animated PSBT",frames(),"Wait for signer selection. Esc cancels. This transaction uses a different seed."),
        ("Unknown","UNRELATED","Expect the unsupported QR warning.")]
    html = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SeedSigner · Universal scan</title>
<style>body{background:#151719;color:white;font:16px system-ui;text-align:center;max-width:48rem;margin:auto;padding:1rem}
h1{font-size:1.4rem}button{background:#383d41;color:white;border:0;border-radius:6px;padding:.7rem;margin:3px;cursor:pointer}
button[aria-pressed=true]{background:#ff9900;color:black}img{width:min(90vw,55vh);image-rendering:pixelated}
strong{color:#ffb444}</style><h1>SeedSigner · Home → Scan</h1>
<p><strong>Public Regtest fixtures only. Never fund these seeds.</strong></p><nav>"""
    panels = ""
    for i,(name,data,hint) in enumerate(samples):
        html += f'<button onclick="show({i})">{name}</button>'
        images = []
        for part in data if isinstance(data,list) else [data]:
            image = qr(part,720)
            assert zxingcpp.read_barcode(image).bytes == (part if isinstance(part,bytes) else part.encode())
            images.append(image)
        buf = BytesIO()
        if len(images)>1:
            images[0].save(buf,"GIF",save_all=True,append_images=images[1:],loop=0,duration=400)
            kind = "gif"
        else:
            images[0].save(buf,"PNG")
            kind = "png"
        panels += f'<section hidden><p>{hint}</p><img alt="{name}" src="data:image/{kind};base64,{b64encode(buf.getvalue()).decode()}"></section>'
    Path("build/scan.html").write_text(html + "</nav>" + panels + """<script>
function show(i){document.querySelectorAll('section').forEach((s,j)=>s.hidden=i!==j);
document.querySelectorAll('button').forEach((b,j)=>b.setAttribute('aria-pressed',i===j))}
show(0)</script>""")


if __name__ == "__main__":
    preview()
    if "--preview" not in sys.argv:
        page()
