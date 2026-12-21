"""Offline targets and LCD previews built only from the public zero-entropy examples."""
from base64 import b64encode
from io import BytesIO
from hashlib import sha256
from pathlib import Path
from PIL import Image
import zxingcpp
from test_backup import example_seed,check_backup,payload
from probe.seedqr_ui import QR


# Row-major module centers from the four public LCD renders on Gh0st OS
# (SeedSigner Lab 0.9.0, python3-qrcode 8.2-1). A different mask can still
# decode successfully but makes the printed transcription example confusing.
DEVICE_GRIDS = {
    (16,False): "8592eba5bddd2997feec1c906bead319b6cd26af29b040983dffe63163e3c1c5",
    (16,True):  "a86fc0c52ae0389379929e7d752e274a47009075c25198008ecc45a1d6f253b7",
    (32,False): "c8898323a3c1d743fdabd5518351de52db4e25bc55ab56cb105b574081c9a2ea",
    (32,True):  "7468f62c358de6b959be02f6bacfce91f6746264e0e1555372f1a383dc73a4d1",
}


def sender():
    sections = []
    for size,compact,n in [(16,False,25),(16,True,21),(32,False,29),(32,True,25)]:
        seed = example_seed(size)
        part = payload(seed,compact)
        side = (n+8)*16
        code = QR().qrimage(part,width=side,height=side,border=4,background_color="white")
        assert zxingcpp.read_barcode(code).bytes == (part if compact else part.encode())
        gray = code.convert("L")
        grid = bytes(gray.getpixel((72+x*16,72+y*16)) < 128 for y in range(n) for x in range(n))
        if sha256(grid).hexdigest() != DEVICE_GRIDS[size,compact]:
            raise ValueError(f"{size}-byte compact={compact} grid differs from the device. Check requirements-host.txt.")
        stream = BytesIO()
        code.save(stream,"PNG")
        data = b64encode(stream.getvalue()).decode()
        title = f"{len(seed.mnemonic_list)} words · {'Compact' if compact else 'Standard'}"
        sections.append(f'<section hidden><img alt="{title}" src="data:image/png;base64,{data}"><b>{title}</b> · {n} × {n} · {seed.get_fingerprint()}</section>')
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SeedSigner Lab · Public SeedQR</title>
<style>
body{max-width:740px;margin:auto;padding:12px;background:#151515;color:#efefef;font:16px/1.45 system-ui;text-align:center}
b{color:#ffa319}button{border:none;border-radius:6px;padding:.6em;margin:3px;color:white;background:#383838;font:inherit;cursor:pointer}
button[aria-pressed=true]{color:black;background:#ffa319}
img{display:block;margin:12px auto;width:min(85vw,51vh,660px);image-rendering:pixelated}
p,h2{margin:.5em 0}
</style>
<h2>SeedSigner Lab · <b>SeedQR</b></h2>
<p>Public zero-entropy examples only. Never fund these wallets.</p>
<button>12 standard</button><button>12 compact</button><button>24 standard</button><button>24 compact</button>
SECTIONS
<p>From Home press 5 → 8 and choose a public example. Choose Done, Backup seed, Export as SeedQR and a format.</p>
<p>Compare the grid, then select Confirm SeedQR. Scan the matching target above. To test a mismatch, switch the word count. Both formats carry the same words for each example. Neither includes a passphrase.</p>
<script>
const buttons=document.querySelectorAll('button'), panels=document.querySelectorAll('section');
function select(index){
 buttons.forEach((b,i)=>b.setAttribute('aria-pressed',i===index));
 panels.forEach((p,i)=>p.hidden=i!==index);
}
buttons.forEach((b,i)=>b.onclick=()=>select(i)); select(0);
</script></html>"""
    Path("build/seedqr.html").write_text(page.replace("SECTIONS","".join(sections)))


if __name__ == "__main__":
    sender()
    standard = check_backup(example_seed(32),False)
    compact = check_backup(example_seed(16),True)
    frames = [standard[0],compact[1],standard[2],compact[3],standard[3],standard[6],compact[6],compact[7],compact[8],compact[-1]]
    sheet = Image.new("RGB",(664,898),"#383838")
    for i, frame in enumerate(frames):
        sheet.paste(frame,(8+328*(i%2),8+178*(i//2)))
    sheet.save("build/seedqr.png")
