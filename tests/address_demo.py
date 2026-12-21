"""Public regtest targets for the address explorer and address verifier."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from PIL import Image
import zxingcpp
from probe.optics import qr
from test_addresses import RECEIVE, CHANGE, NEXT, DESCRIPTOR, explore, verify


def sender():
    items = [("Descriptor", DESCRIPTOR, "2 of 3 · 0fb882ff · 03cd0a2b · 0f889044"),
             ("Receive #5", RECEIVE, RECEIVE), ("Change #4", CHANGE, CHANGE), ("Receive #14", NEXT, NEXT)]
    sections = []
    for name,value,caption in items:
        buf = BytesIO()
        img = qr(value,660)
        assert zxingcpp.read_barcode(img).text == value
        img.save(buf,"PNG")
        data = b64encode(buf.getvalue()).decode()
        sections.append(f'<section hidden><img alt="{name}" src="data:image/png;base64,{data}"><code>{caption}</code></section>')
    buttons = "".join(f'<button>{name}</button>' for name,_,_ in items)
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SeedSigner Lab · Address tests</title>
<style>
body{max-width:740px;margin:auto;padding:12px;background:#151515;color:#efefef;font:16px/1.45 system-ui;text-align:center}
b{color:#ffa319}button{border:none;border-radius:6px;padding:.6em;margin:3px;color:white;background:#383838;font:inherit;cursor:pointer}
button[aria-pressed=true]{color:black;background:#ffa319}
img{display:block;margin:12px auto;width:min(85vw,51vh,660px);image-rendering:pixelated}
p,h2{margin:.5em 0}code{overflow-wrap:anywhere}
</style>
<h2>SeedSigner Lab · <b>Regtest</b></h2>
<p>Public 2-of-3 test wallet. Never send funds to these addresses.</p>
BUTTONS
SECTIONS
<p><b>Explore</b> · Choose Regtest in Settings. In Tools press 7. Choose Scan wallet descriptor and scan the descriptor. Select Receive or Change and compare the full address at the indicated index.</p>
<p><b>Verify</b> · In Tools press F then Enter. Display an address above and scan it first. Switch to Descriptor when prompted. Check the policy and fingerprints, then confirm the branch and index on the device.</p>
<script>
const buttons=document.querySelectorAll('button'), panels=document.querySelectorAll('section');
function select(index){
 buttons.forEach((b,i)=>b.setAttribute('aria-pressed',i===index));
 panels.forEach((p,i)=>p.hidden=i!==index);
}
buttons.forEach((b,i)=>b.onclick=()=>select(i)); select(0);
</script></html>"""
    Path("build/addresses.html").write_text(page.replace("BUTTONS",buttons).replace("SECTIONS","".join(sections)))


def preview():
    images = explore()
    codes = [im for im in images if zxingcpp.read_barcode(im)]
    success = [verify(address)[1][-1] for address in (RECEIVE,CHANGE)]
    sheet = Image.new("RGB",(664,898),"#383838")
    for i, frame in enumerate([images[0],images[1],images[2],images[4],codes[0],codes[1],images[-6],codes[2],*success]):
        sheet.paste(frame,(8+328*(i%2),8+178*(i//2)))
    sheet.save("build/addresses.png")


if __name__ == "__main__":
    sender()
    preview()
