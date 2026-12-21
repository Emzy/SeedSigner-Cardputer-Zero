"""Generate offline camera targets, display previews and a local Debian package."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
import tarfile

from PIL import Image, ImageDraw

from probe.optics import STATIC, INCOMING, Scan, qr, output

BUILD = Path("build")
NAME = "seedsigner-cardputer"


def png(image):
    buf = BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def demo():
    from probe.app import App, render
    for count, last in ((12, "0003"), (24, "0102")):
        qr("0000" * (count - 1) + last, 520).save(BUILD / f"public-seedqr-{count}.png")
    app = App()
    for name, keys in [("home", []), ("load", ["5","4"]), ("finalize", ["7","4"])]:
        for key in keys:
            app.handle(key)
        render(app).save(BUILD / f"{name}.png")
    scan = Scan()
    for part in INCOMING:
        scan.receive(part)
    frames = [output(scan.frames, i) for i in range(len(scan.frames))]
    frames[0].save(BUILD / "preview.png")
    frames[0].save(BUILD / "echo.gif", save_all=True, append_images=frames[1:], duration=300, loop=0)
    targets = [b64encode(png(qr(text, 520))).decode() for text in [STATIC, *INCOMING]]
    page = """<!doctype html><meta charset="utf-8"><title>SeedSigner QR test</title>
<style>body{background:#101922;color:white;text-align:center;font:18px system-ui}
button{padding:10px;margin:6px;font:inherit}img{max-width:90vw;max-height:62vh;image-rendering:pixelated}</style>
<h2>SeedSigner · CardputerZero</h2><p>Public test data only. Point the device camera at the code.</p>
<button onclick="setMode(false)">Static</button><button onclick="setMode(true)">Animated PSBT</button>
<p><img id="target" alt="Test QR"></p><span id="label"></span>
<script>const frames=TARGETS;
let i=0,timer;
function show(){
 document.getElementById('target').src='data:image/png;base64,'+frames[i];
 document.getElementById('label').textContent=i?'Input '+i+' / '+(frames.length-1)+' · Expect 8 output frames':'Expect a static echo';
}
function setMode(animated){
 clearInterval(timer);i=animated?1:0;show();
 if(animated)timer=setInterval(()=>{i=i%(frames.length-1)+1;show()},450);
}
show()</script>"""
    import json
    (BUILD / "targets.html").write_text(page.replace("TARGETS", json.dumps(targets)))


def archive(files):
    stream = BytesIO()
    with tarfile.open(fileobj=stream, mode="w:xz", format=tarfile.GNU_FORMAT) as tar:
        # dpkg requires explicit parent entries before unpacking each file.
        directories = {parent for name in files for parent in Path(name).parents}
        for directory in sorted(directories):
            item = tarfile.TarInfo("./" if directory == Path(".") else "./" + directory.as_posix())
            item.type = tarfile.DIRTYPE
            item.mode = 0o755
            tar.addfile(item)
        for path, data in sorted(files.items()):
            item = tarfile.TarInfo("./" + path)
            item.size = len(data)
            item.mode = 0o755 if path.startswith("usr/bin/") else 0o644
            tar.addfile(item, BytesIO(data))
    return stream.getvalue()


def package():
    icon = Image.new("RGB", (96,96), "#101922")
    pen = ImageDraw.Draw(icon)
    for x,y in [(10,10),(54,10),(10,54)]:
        pen.rectangle((x,y,x+31,y+31), outline="#66e5c4", width=6)
        pen.rectangle((x+12,y+12,x+19,y+19), fill="white")
    pen.line([(54,57),(70,57),(70,83),(86,83)], fill="#ffb74b", width=7)
    licenses = (
        "LICENSE",
        "probe/SeedSigner-LICENSE.md",
        "probe/ur2/LICENSE",
        "embit/LICENSE",
        "urtypes/LICENSE",
        "urtypes/cbor/COPYING",
    )
    files = {
        f"usr/bin/{NAME}": Path("packaging", NAME).read_bytes(),
        f"usr/share/APPLaunch/applications/{NAME}.desktop": Path("packaging", NAME+".desktop").read_bytes(),
        f"usr/share/APPLaunch/share/images/{NAME}.png": png(icon),
        f"usr/share/doc/{NAME}/copyright": b"\n\n".join(
            Path(path).read_bytes().rstrip() for path in licenses
        ) + b"\n",
    }
    for root in ("probe", "seedsigner", "embit", "urtypes"):
        for path in Path(root).rglob("*"):
            if path.is_file() and (path.suffix in (".py", ".b64", ".otf") or
                                   path.name in ("LICENSE", "COPYING", "libsecp256k1_linux_aarch64.so")):
                files[f"usr/lib/{NAME}/{path}"] = path.read_bytes()
    control = Path("packaging/control").read_bytes()
    version = next(line.split()[1] for line in control.decode().splitlines() if line.startswith("Version:"))
    members = [("debian-binary", b"2.0\n"),
               ("control.tar.xz", archive({"control": control})),
               ("data.tar.xz", archive(files))]
    with (BUILD / f"{NAME}_{version}_arm64.deb").open("wb") as out:
        out.write(b"!<arch>\n")
        for name, data in members:
            out.write(f"{name:16}{0:<12}{0:<6}{0:<6}{'100644':8}{len(data):<10}`\n".encode())
            out.write(data)
            if len(data) % 2:
                out.write(b"\n")


if __name__ == "__main__":
    BUILD.mkdir(exist_ok=True)
    demo()
    package()
